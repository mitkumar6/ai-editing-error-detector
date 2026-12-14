import hashlib
import hmac
import json
import re
import secrets
import smtplib
import sqlite3
import time
from contextlib import closing
from email.message import EmailMessage
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import streamlit as st
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from streamlit.errors import StreamlitSecretNotFoundError

ACCOUNT_DB = Path(__file__).resolve().with_name("demo_accounts.db")
MAX_PASSWORD_LENGTH = 1024
PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    type=Type.ID,
)
MIN_PASSWORD_LENGTH = 12
LEGACY_DEFAULT_ADMIN_HASH = (
    "240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9"
)


def get_secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except StreamlitSecretNotFoundError:
        return default


def hash_password(password):
    return PASSWORD_HASHER.hash(password)


def valid_email(email):
    return len(email) <= 254 and bool(
        re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
    )


def registration_is_enabled():
    value = get_secret("ALLOW_REGISTRATION", True)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def initialize_demo_users():
    admin_username = get_secret("ADMIN_USERNAME")
    admin_email = get_secret("ADMIN_EMAIL")
    admin_password = get_secret("ADMIN_PASSWORD")
    admin_settings = (admin_username, admin_email, admin_password)
    if (admin_username or admin_password) and not all(admin_settings):
        raise RuntimeError(
            "Set ADMIN_USERNAME, ADMIN_EMAIL, and ADMIN_PASSWORD together in Streamlit secrets."
        )
    if all(admin_settings):
        admin_username = str(admin_username).strip().lower()
        admin_email = str(admin_email).strip().lower()
        admin_password = str(admin_password)
        if not re.fullmatch(r"[a-z0-9_.-]{3,32}", admin_username):
            raise RuntimeError("ADMIN_USERNAME must be 3-32 letters, numbers, dots, underscores, or hyphens.")
        if not valid_email(admin_email):
            raise RuntimeError("ADMIN_EMAIL must be a valid email address.")
        if not 16 <= len(admin_password) <= MAX_PASSWORD_LENGTH:
            raise RuntimeError(
                "ADMIN_PASSWORD must contain 16-1,024 characters."
            )
    otp_pepper = get_secret("OTP_PEPPER")
    if otp_pepper and len(str(otp_pepper)) < 32:
        raise RuntimeError("OTP_PEPPER must contain at least 32 characters.")

    with closing(sqlite3.connect(ACCOUNT_DB)) as connection, connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS demo_users (
                username TEXT PRIMARY KEY,
                email TEXT NOT NULL,
                password_hash TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_events (
                id INTEGER PRIMARY KEY,
                subject_hash TEXT NOT NULL,
                event_type TEXT NOT NULL,
                occurred_at REAL NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS auth_events_lookup "
            "ON auth_events(subject_hash, event_type, occurred_at)"
        )
        connection.execute(
            "DELETE FROM auth_events WHERE occurred_at < ?",
            (time.time() - 30 * 24 * 60 * 60,),
        )

        if all(admin_settings):
            existing = connection.execute(
                "SELECT username, password_hash FROM demo_users WHERE lower(username) = ?",
                (admin_username,),
            ).fetchone()
            if existing is None:
                email_exists = connection.execute(
                    "SELECT 1 FROM demo_users WHERE lower(email) = ?",
                    (admin_email,),
                ).fetchone()
                if email_exists:
                    raise RuntimeError("ADMIN_EMAIL is already assigned to another account.")
                connection.execute(
                    "INSERT INTO demo_users (username, email, password_hash) VALUES (?, ?, ?)",
                    (admin_username, admin_email, hash_password(admin_password)),
                )
            elif existing[1] == LEGACY_DEFAULT_ADMIN_HASH:
                connection.execute(
                    "UPDATE demo_users SET email = ?, password_hash = ? WHERE username = ?",
                    (admin_email, hash_password(admin_password), existing[0]),
                )


def lookup_demo_user(identifier):
    normalized = identifier.strip().lower()
    if not normalized:
        return None
    with closing(sqlite3.connect(ACCOUNT_DB)) as connection:
        row = connection.execute(
            """
            SELECT username, email, password_hash
            FROM demo_users
            WHERE lower(username) = ? OR lower(email) = ?
            LIMIT 1
            """,
            (normalized, normalized),
        ).fetchone()
    if row is None:
        return None
    return {"username": row[0], "email": row[1], "password_hash": row[2]}


def save_demo_user(username, email, password_hash):
    with closing(sqlite3.connect(ACCOUNT_DB)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT 1 FROM demo_users WHERE lower(username) = ? OR lower(email) = ?",
            (username.lower(), email.lower()),
        ).fetchone()
        if existing:
            raise ValueError("That username or email is already registered.")
        connection.execute(
            """
            INSERT INTO demo_users (username, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (username, email, password_hash),
        )


def update_demo_password(username, password_hash):
    with closing(sqlite3.connect(ACCOUNT_DB)) as connection, connection:
        connection.execute(
            "UPDATE demo_users SET password_hash = ? WHERE username = ?",
            (password_hash, username),
        )


def password_matches(username, password, stored_hash):
    if username.lower() == "admin" and stored_hash == LEGACY_DEFAULT_ADMIN_HASH:
        return False
    if stored_hash.startswith("$argon2"):
        try:
            matches = PASSWORD_HASHER.verify(stored_hash, password)
        except (InvalidHashError, VerificationError, VerifyMismatchError):
            return False
        if matches and PASSWORD_HASHER.check_needs_rehash(stored_hash):
            update_demo_password(username, hash_password(password))
        return matches

    legacy_hash = hashlib.sha256(password.encode()).hexdigest()
    if hmac.compare_digest(stored_hash, legacy_hash):
        update_demo_password(username, hash_password(password))
        return True
    return False


def auth_subject_hash(identifier):
    normalized = identifier.strip().lower().encode()
    return hashlib.sha256(normalized).hexdigest()


def count_auth_events(identifier, event_type, window_seconds):
    cutoff = time.time() - window_seconds
    with closing(sqlite3.connect(ACCOUNT_DB)) as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) FROM auth_events
            WHERE subject_hash = ? AND event_type = ? AND occurred_at >= ?
            """,
            (auth_subject_hash(identifier), event_type, cutoff),
        ).fetchone()
    return row[0]


def record_auth_event(identifier, event_type):
    with closing(sqlite3.connect(ACCOUNT_DB)) as connection, connection:
        connection.execute(
            """
            INSERT INTO auth_events (subject_hash, event_type, occurred_at)
            VALUES (?, ?, ?)
            """,
            (auth_subject_hash(identifier), event_type, time.time()),
        )


def clear_auth_events(identifier, event_type):
    with closing(sqlite3.connect(ACCOUNT_DB)) as connection, connection:
        connection.execute(
            "DELETE FROM auth_events WHERE subject_hash = ? AND event_type = ?",
            (auth_subject_hash(identifier), event_type),
        )


def hash_otp(otp):
    pepper = get_secret("OTP_PEPPER")
    if pepper:
        key = str(pepper).encode()
    else:
        if "_otp_pepper" not in st.session_state:
            st.session_state["_otp_pepper"] = secrets.token_bytes(32)
        key = st.session_state["_otp_pepper"]
    return hmac.new(key, otp.encode(), hashlib.sha256).hexdigest()


def initialize_auth():
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
    if "auth_page" not in st.session_state:
        st.session_state.auth_page = "Login"
    initialize_demo_users()
    if (
        "password_reset" not in st.session_state
        or "requested" not in st.session_state.password_reset
    ):
        st.session_state.password_reset = {
            "requested": False,
            "username": None,
            "otp_hash": None,
            "expires_at": 0,
            "attempts": 0,
            "sent_at": 0,
        }


def find_user(identifier):
    user = lookup_demo_user(identifier)
    return user["username"] if user else None


def send_otp_email(recipient, otp):
    resend_api_key = get_secret("RESEND_API_KEY")
    if resend_api_key:
        sender = get_secret(
            "EMAIL_FROM",
            "AI Editing Error Detector <onboarding@resend.dev>",
        )
        payload = json.dumps({
            "from": sender,
            "to": [recipient],
            "subject": "AI Editing Error Detector - Password Reset OTP",
            "text": (
                f"Your password reset OTP is {otp}.\n\n"
                "This code expires in 10 minutes. Do not share it with anyone."
            ),
        }).encode()
        request = Request(
            "https://api.resend.com/emails",
            data=payload,
            headers={
                "Authorization": f"Bearer {resend_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=15) as response:
            if response.status >= 400:
                raise RuntimeError("Email provider rejected the OTP request.")
        return

    smtp_host = get_secret("SMTP_HOST")
    smtp_port = int(get_secret("SMTP_PORT", 465))
    smtp_username = get_secret("SMTP_USERNAME")
    smtp_password = get_secret("SMTP_PASSWORD")
    sender = get_secret("SMTP_FROM", smtp_username)

    if not all((smtp_host, smtp_username, smtp_password, sender)):
        raise RuntimeError("Email service is not configured. Add SMTP settings to Streamlit secrets.")

    message = EmailMessage()
    message["Subject"] = "AI Editing Error Detector - Password Reset OTP"
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        "Your password reset OTP is "
        f"{otp}.\n\nThis code expires in 10 minutes. "
        "Do not share it with anyone."
    )

    server_class = smtplib.SMTP_SSL if smtp_port == 465 else smtplib.SMTP
    with server_class(smtp_host, smtp_port, timeout=15) as server:
        if smtp_port != 465:
            server.starttls()
        server.login(smtp_username, smtp_password)
        server.send_message(message)


def show_auth_header(title, subtitle):
    st.markdown(
        f"""
        <div style="max-width:480px;margin:0 auto;padding:24px 0 8px;text-align:center;">
            <h2 style="color:#f6f9ff !important;">{title}</h2>
            <p style="color:#cbd5e1;">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def auth_navigation():
    if registration_is_enabled():
        columns = st.columns(3)
        login_column, register_column, forgot_column = columns
        with register_column:
            if st.button("Register", use_container_width=True):
                st.session_state.auth_page = "Register"
                st.rerun()
    else:
        login_column, forgot_column = st.columns(2)
    with login_column:
        if st.button("Log In", use_container_width=True):
            st.session_state.auth_page = "Login"
            st.rerun()
    with forgot_column:
        if st.button("Forgot Password", use_container_width=True):
            st.session_state.auth_page = "Forgot Password"
            st.rerun()


def login_page():
    show_auth_header("Welcome Back", "Sign in with your registered account")
    with st.form("login_form", clear_on_submit=False):
        identifier = st.text_input("Email or Username", max_chars=254)
        password = st.text_input("Password", type="password", max_chars=MAX_PASSWORD_LENGTH)
        submitted = st.form_submit_button("Log In", use_container_width=True)

    if submitted:
        user = lookup_demo_user(identifier)
        subject = user["username"] if user else identifier.strip().lower()
        if count_auth_events(subject, "login_failed", 900) >= 5:
            st.error("Too many sign-in attempts. Please wait 15 minutes before trying again.")
        elif user and password_matches(
            user["username"], password, user["password_hash"]
        ):
            clear_auth_events(subject, "login_failed")
            st.session_state.logged_in = True
            st.session_state.username = user["username"]
            st.rerun()
        else:
            record_auth_event(subject, "login_failed")
            st.error("Invalid username/email or password")

    auth_navigation()


def register_page():
    if not registration_is_enabled():
        st.info("New account registration is disabled.")
        auth_navigation()
        return
    show_auth_header("Create an Account", "Register for this demo workspace")
    with st.form("register_form", clear_on_submit=True):
        username = st.text_input("Username", max_chars=32)
        email = st.text_input("Email", max_chars=254)
        password = st.text_input(
            "Password", type="password", max_chars=MAX_PASSWORD_LENGTH
        )
        confirm_password = st.text_input(
            "Confirm Password", type="password", max_chars=MAX_PASSWORD_LENGTH
        )
        submitted = st.form_submit_button("Create Account", use_container_width=True)

    if submitted:
        username = username.strip().lower()
        email = email.strip().lower()

        if not username or not email or not password or not confirm_password:
            st.error("Please complete every field.")
        elif not re.fullmatch(r"[a-z0-9_.-]{3,32}", username):
            st.error("Username must be 3-32 letters, numbers, dots, underscores, or hyphens.")
        elif not valid_email(email):
            st.error("Please enter a valid email address.")
        elif count_auth_events(email, "registration", 3600) >= 3:
            st.error("Too many registration attempts for this email. Please try again later.")
        elif len(password) < MIN_PASSWORD_LENGTH:
            st.error(f"Password must contain at least {MIN_PASSWORD_LENGTH} characters.")
        elif password != confirm_password:
            st.error("Passwords do not match.")
        else:
            record_auth_event(email, "registration")
            try:
                save_demo_user(username, email, hash_password(password))
            except ValueError:
                st.error("That username or email is unavailable.")
            else:
                st.session_state.auth_page = "Login"
                st.success("Account created. You can now log in.")
                st.rerun()

    auth_navigation()


def forgot_password_page():
    show_auth_header("Reset Your Password", "Verify your registered email with a one-time OTP")
    reset = st.session_state.password_reset

    if not reset["requested"]:
        with st.form("request_otp_form", clear_on_submit=True):
            identifier = st.text_input("Email or Username", max_chars=254)
            submitted = st.form_submit_button("Send OTP", use_container_width=True)

        if submitted:
            user = lookup_demo_user(identifier)
            now = time.time()
            username = user["username"] if user else None
            within_cooldown = now - reset["sent_at"] < 60
            rate_limited = bool(
                username
                and count_auth_events(username, "otp_request", 3600) >= 3
            )
            otp_hash = None
            expires_at = now + 600

            if user and not within_cooldown and not rate_limited:
                otp = f"{secrets.randbelow(1_000_000):06d}"
                record_auth_event(user["username"], "otp_request")
                try:
                    send_otp_email(user["email"], otp)
                except (
                    ValueError,
                    smtplib.SMTPException,
                    HTTPError,
                    OSError,
                    RuntimeError,
                ):
                    username = None
                else:
                    otp_hash = hash_otp(otp)

            st.session_state.password_reset = {
                "requested": True,
                "username": username if otp_hash else None,
                "otp_hash": otp_hash,
                "expires_at": expires_at,
                "attempts": 0,
                "sent_at": reset["sent_at"] if within_cooldown else now,
            }
            st.info(
                "If the account exists, an OTP was sent. Check your email or contact the administrator."
            )
            st.rerun()
    else:
        username = reset["username"]

        with st.form("verify_otp_form", clear_on_submit=False):
            otp = st.text_input("6-digit OTP", max_chars=6)
            new_password = st.text_input(
                "New Password", type="password", max_chars=MAX_PASSWORD_LENGTH
            )
            confirm_password = st.text_input(
                "Confirm New Password",
                type="password",
                max_chars=MAX_PASSWORD_LENGTH,
            )
            submitted = st.form_submit_button("Verify and Reset", use_container_width=True)

        if submitted:
            if time.time() > reset["expires_at"]:
                st.session_state.password_reset = {
                    "requested": False,
                    "username": None,
                    "otp_hash": None,
                    "expires_at": 0,
                    "attempts": 0,
                    "sent_at": reset["sent_at"],
                }
                st.error("The OTP expired. Request a new one.")
                st.rerun()
            elif (
                reset["attempts"] >= 5
                or (
                    username
                    and count_auth_events(username, "otp_verify_failed", 600) >= 5
                )
            ):
                st.error("Too many incorrect attempts. Request a new OTP.")
            elif (
                not username
                or not otp.isdigit()
                or len(otp) != 6
                or not reset["otp_hash"]
                or not hmac.compare_digest(hash_otp(otp), reset["otp_hash"])
            ):
                st.session_state.password_reset["attempts"] += 1
                if username:
                    record_auth_event(username, "otp_verify_failed")
                st.error("Invalid OTP.")
            elif len(new_password) < MIN_PASSWORD_LENGTH:
                st.error(f"Password must contain at least {MIN_PASSWORD_LENGTH} characters.")
            elif new_password != confirm_password:
                st.error("Passwords do not match.")
            else:
                update_demo_password(username, hash_password(new_password))
                clear_auth_events(username, "otp_verify_failed")
                st.session_state.password_reset = {
                    "requested": False,
                    "username": None,
                    "otp_hash": None,
                    "expires_at": 0,
                    "attempts": 0,
                    "sent_at": 0,
                }
                st.session_state.auth_page = "Login"
                st.success("Password reset successfully. You can now log in.")
                st.rerun()

        if st.button("Request a new OTP"):
            st.session_state.password_reset = {
                "requested": False,
                "username": None,
                "otp_hash": None,
                "expires_at": 0,
                "attempts": 0,
                "sent_at": reset["sent_at"],
            }
            st.rerun()

    auth_navigation()



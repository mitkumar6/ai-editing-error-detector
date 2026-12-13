import streamlit as st
import cv2
import numpy as np
from PIL import Image
import tempfile
import os
import pandas as pd
import hashlib
import secrets
import smtplib
import time
import sqlite3
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from email.message import EmailMessage
from streamlit.errors import StreamlitSecretNotFoundError
from pathlib import Path

# ---------- AUTHENTICATION ----------
st.set_page_config(
    page_title="AI Editing Error Detector",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "auth_page" not in st.session_state:
    st.session_state.auth_page = "Login"
ACCOUNT_DB = Path(__file__).resolve().with_name("demo_accounts.db")


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def get_secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except StreamlitSecretNotFoundError:
        return default


def initialize_demo_users():
    with sqlite3.connect(ACCOUNT_DB) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS demo_users (
                username TEXT PRIMARY KEY,
                email TEXT NOT NULL,
                password_hash TEXT NOT NULL
            )
            """
        )
        admin_email = get_secret("ADMIN_EMAIL", "admin@example.com").strip().lower()
        connection.execute(
            """
            INSERT INTO demo_users (username, email, password_hash)
            VALUES (?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET email = excluded.email
            """,
            ("admin", admin_email, hash_password("admin123")),
        )


def load_demo_users():
    with sqlite3.connect(ACCOUNT_DB) as connection:
        rows = connection.execute(
            "SELECT username, email, password_hash FROM demo_users"
        ).fetchall()
    return {
        username: {"email": email, "password_hash": password_hash}
        for username, email, password_hash in rows
    }


def save_demo_user(username, email, password_hash):
    with sqlite3.connect(ACCOUNT_DB) as connection:
        connection.execute(
            """
            INSERT INTO demo_users (username, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (username, email, password_hash),
        )


def update_demo_password(username, password_hash):
    with sqlite3.connect(ACCOUNT_DB) as connection:
        connection.execute(
            "UPDATE demo_users SET password_hash = ? WHERE username = ?",
            (password_hash, username),
        )


initialize_demo_users()
if "demo_users" not in st.session_state:
    st.session_state.demo_users = load_demo_users()
if "password_reset" not in st.session_state:
    st.session_state.password_reset = {
        "username": None,
        "otp_hash": None,
        "expires_at": 0,
        "attempts": 0,
        "sent_at": 0,
    }

def find_user(identifier):
    normalized = identifier.strip().lower()
    if normalized in st.session_state.demo_users:
        return normalized
    for username, details in st.session_state.demo_users.items():
        if details["email"].lower() == normalized:
            return username
    return None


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
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Log In", use_container_width=True):
            st.session_state.auth_page = "Login"
            st.rerun()
    with col2:
        if st.button("Register", use_container_width=True):
            st.session_state.auth_page = "Register"
            st.rerun()
    with col3:
        if st.button("Forgot Password", use_container_width=True):
            st.session_state.auth_page = "Forgot Password"
            st.rerun()

def login_page():
    show_auth_header("Welcome Back", "Please sign in to your account")
    with st.form("login_form", clear_on_submit=False):
        identifier = st.text_input("Email or Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log In", use_container_width=True)

    if submitted:
        username = find_user(identifier)
        if username and hash_password(password) == st.session_state.demo_users[username]["password_hash"]:
            st.session_state.logged_in = True
            st.rerun()
        st.error("Invalid username/email or password")

    auth_navigation()

def register_page():
    show_auth_header("Create an Account", "Register for this demo workspace")
    with st.form("register_form", clear_on_submit=True):
        username = st.text_input("Username")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        confirm_password = st.text_input("Confirm Password", type="password")
        submitted = st.form_submit_button("Create Account", use_container_width=True)

    if submitted:
        username = username.strip()
        email = email.strip().lower()
        username_exists = username.lower() in st.session_state.demo_users
        email_exists = any(
            details["email"].lower() == email
            for details in st.session_state.demo_users.values()
        )

        if not username or not email or not password or not confirm_password:
            st.error("Please complete every field.")
        elif len(username) < 3:
            st.error("Username must contain at least 3 characters.")
        elif "@" not in email or "." not in email:
            st.error("Please enter a valid email address.")
        elif username_exists or email_exists:
            st.error("That username or email is already registered.")
        elif len(password) < 6:
            st.error("Password must contain at least 6 characters.")
        elif password != confirm_password:
            st.error("Passwords do not match.")
        else:
            password_hash = hash_password(password)
            save_demo_user(username.lower(), email, password_hash)
            st.session_state.demo_users[username.lower()] = {
                "email": email,
                "password_hash": password_hash,
            }
            st.session_state.auth_page = "Login"
            st.success("Account created. You can now log in.")
            st.rerun()

    auth_navigation()

def forgot_password_page():
    show_auth_header("Reset Your Password", "Verify your registered email with a one-time OTP")
    reset = st.session_state.password_reset

    if reset["username"] is None:
        with st.form("request_otp_form", clear_on_submit=True):
            identifier = st.text_input("Email or Username")
            submitted = st.form_submit_button("Send OTP", use_container_width=True)

        if submitted:
            username = find_user(identifier)
            if username is None:
                st.error("No account was found for that username or email.")
            elif time.time() - reset["sent_at"] < 60:
                st.error("Please wait before requesting another OTP.")
            else:
                otp = f"{secrets.randbelow(1_000_000):06d}"
                try:
                    send_otp_email(st.session_state.demo_users[username]["email"], otp)
                except (smtplib.SMTPException, HTTPError, OSError, RuntimeError) as exc:
                    st.error(f"Could not send the OTP email: {exc}")
                else:
                    st.session_state.password_reset = {
                        "username": username,
                        "otp_hash": hash_password(otp),
                        "expires_at": time.time() + 600,
                        "attempts": 0,
                        "sent_at": time.time(),
                    }
                    st.success("OTP sent to your registered email address.")
                    st.rerun()
    else:
        username = reset["username"]
        email = st.session_state.demo_users[username]["email"]
        st.info(f"OTP sent to {email[:2]}***@{email.split('@')[-1]}")

        with st.form("verify_otp_form", clear_on_submit=False):
            otp = st.text_input("6-digit OTP", max_chars=6)
            new_password = st.text_input("New Password", type="password")
            confirm_password = st.text_input("Confirm New Password", type="password")
            submitted = st.form_submit_button("Verify and Reset", use_container_width=True)

        if submitted:
            if time.time() > reset["expires_at"]:
                st.session_state.password_reset = {
                    "username": None,
                    "otp_hash": None,
                    "expires_at": 0,
                    "attempts": 0,
                    "sent_at": reset["sent_at"],
                }
                st.error("The OTP expired. Request a new one.")
                st.rerun()
            elif reset["attempts"] >= 5:
                st.error("Too many incorrect attempts. Request a new OTP.")
            elif not otp.isdigit() or hash_password(otp) != reset["otp_hash"]:
                st.session_state.password_reset["attempts"] += 1
                st.error("Invalid OTP.")
            elif len(new_password) < 6:
                st.error("Password must contain at least 6 characters.")
            elif new_password != confirm_password:
                st.error("Passwords do not match.")
            else:
                password_hash = hash_password(new_password)
                update_demo_password(username, password_hash)
                st.session_state.demo_users[username]["password_hash"] = password_hash
                st.session_state.password_reset = {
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
                "username": None,
                "otp_hash": None,
                "expires_at": 0,
                "attempts": 0,
                "sent_at": reset["sent_at"],
            }
            st.rerun()

    auth_navigation()

if not st.session_state.logged_in:
    st.caption("Demo authentication only - accounts are stored for this browser session.")
    if st.session_state.auth_page == "Register":
        register_page()
    elif st.session_state.auth_page == "Forgot Password":
        forgot_password_page()
    else:
        login_page()
    st.stop()

option = st.sidebar.selectbox(
    "Choose Media Type",
    ["Photo Analysis", "Video Analysis"]
)

if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    st.rerun()

# ---------- Professional Option 3: colorful card-based dashboard ----------
st.markdown(
    """
<style>
.stApp {
    background:
        radial-gradient(circle at 85% 0%, rgba(16, 185, 129, 0.17), transparent 36%),
        radial-gradient(circle at 12% 20%, rgba(56, 189, 248, 0.13), transparent 38%),
        #080d1b;
    color: var(--text);
}

[data-testid="stHeader"] { background: rgba(8, 13, 27, 0.8); }
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #101a33 0%, #0c1428 100%);
    border-right: 1px solid var(--border);
}

[data-testid="stSidebar"] * { color: #e8efff; }
h1, h2, h3 { color: #f6f9ff !important; }
p, label, .stMarkdown { color: #c5d2e8; }

.hero {
    padding: 24px 28px;
    border: 1px solid var(--border);
    border-radius: 22px;
    background: linear-gradient(135deg, rgba(16, 185, 129, 0.17), rgba(124, 58, 237, 0.22)),
                rgba(17, 26, 49, 0.88);
    margin: 4px 0 22px 0;
}
</style>
""",
    unsafe_allow_html=True,
)
# ---------- Navigation callback ----------
def set_page(target):
    st.session_state["nav"] = target

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("## 🎬 AI Detector")
    st.caption("Media quality workspace")
    st.divider()
    if "nav" not in st.session_state:
        st.session_state["nav"] = "Dashboard"
    page = st.radio(
        "WORKSPACE",
        ["Dashboard", "Photo Analysis", "Video Analysis"],
        key="nav",
        label_visibility="visible",
    )
    st.divider()
    st.markdown("**Analysis modules**")
    st.caption("📷 Image quality checks")
    st.caption("🎥 Sampled video-frame checks")
    st.markdown("---")
    st.caption("")

# ---------- Shared analysis logic (kept from original project) ----------
def analyze_image(image):
    img = np.array(image.convert("RGB"))
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)

    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    issues = []
    if brightness < 60:
        issues.append("Image may be too dark.")
    elif brightness > 200:
        issues.append("Image may be too bright.")
    if contrast < 25:
        issues.append("Low contrast detected.")
    if sharpness < 80:
        issues.append("Image may be blurry.")

    return brightness, contrast, sharpness, issues

def analyze_photo_advanced(image):
    """Rule-based photo diagnostics; scores are indicators, not an AI verdict."""
    rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    # Exposure clipping: pixels near the darkest / brightest ends.
    dark_pixels = float(np.mean(gray <= 5) * 100)
    bright_pixels = float(np.mean(gray >= 250) * 100)

    # Edge density is a simple measure of visible local detail.
    edges = cv2.Canny(gray, 100, 200)
    edge_density = float(np.mean(edges > 0) * 100)

    # Estimate high-frequency noise from the difference to a lightly blurred image.
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    residual = gray.astype(np.float32) - blurred.astype(np.float32)
    noise_estimate = float(np.median(np.abs(residual - np.median(residual))) * 1.4826)

    channel_means = rgb.mean(axis=(0, 1))
    red_mean, green_mean, blue_mean = [float(x) for x in channel_means]
    color_cast = max(red_mean, green_mean, blue_mean) - min(red_mean, green_mean, blue_mean)

    issues = []
    if brightness < 60:
        issues.append(("Low exposure", "The image is relatively dark. Check shadow detail before brightening."))
    elif brightness > 200:
        issues.append(("High exposure", "The image is relatively bright. Check whether highlight detail is lost."))
    if contrast < 25:
        issues.append(("Low contrast", "The tonal range is narrow. Consider a careful contrast adjustment."))
    if sharpness < 80:
        issues.append(("Possible softness / blur", "Edge detail is low. Check focus and motion blur; this metric alone cannot identify the cause."))
    if dark_pixels > 3:
        issues.append(("Crushed blacks risk", f"{dark_pixels:.1f}% of pixels are near black; inspect shadow detail."))
    if bright_pixels > 3:
        issues.append(("Clipped highlights risk", f"{bright_pixels:.1f}% of pixels are near white; inspect highlight detail."))
    if color_cast > 25:
        issues.append(("Possible color cast", "RGB channel averages differ noticeably. Check white balance and intended color grading."))
    if noise_estimate > 12:
        issues.append(("Possible image noise", "High-frequency variation is elevated. Inspect the image at 100% before applying denoising."))

    # Transparent, explainable heuristic score; not a learned AI confidence.
    penalties = min(dark_pixels * 1.2, 15) + min(bright_pixels * 1.2, 15)
    penalties += 12 if brightness < 45 or brightness > 220 else 0
    penalties += 10 if contrast < 18 else 0
    penalties += 15 if sharpness < 40 else (7 if sharpness < 80 else 0)
    penalties += 8 if color_cast > 40 else 0
    penalties += 8 if noise_estimate > 18 else 0
    quality_score = int(max(0, min(100, round(100 - penalties))))

    histogram = pd.DataFrame({
        "Red": cv2.calcHist([rgb], [0], None, [32], [0, 256]).flatten(),
        "Green": cv2.calcHist([rgb], [1], None, [32], [0, 256]).flatten(),
        "Blue": cv2.calcHist([rgb], [2], None, [32], [0, 256]).flatten(),
    })
    histogram.index.name = "Intensity range (32 bins)"

    return {
        "brightness": brightness,
        "contrast": contrast,
        "sharpness": sharpness,
        "dark_pixels": dark_pixels,
        "bright_pixels": bright_pixels,
        "edge_density": edge_density,
        "noise_estimate": noise_estimate,
        "red_mean": red_mean,
        "green_mean": green_mean,
        "blue_mean": blue_mean,
        "color_cast": color_cast,
        "quality_score": quality_score,
        "issues": issues,
        "histogram": histogram,
    }


def analyze_video_frames(cap, frame_count, fps, sample_indices):
    """Analyze evenly sampled frames and summarize temporal visual stability."""
    results = []
    previous_gray = None
    motion_scores = []

    for frame_index in sample_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(frame_index))
        ret, frame = cap.read()
        if not ret:
            continue

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_image = Image.fromarray(rgb_frame)
        advanced = analyze_photo_advanced(frame_image)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        motion_score = 0.0
        if previous_gray is not None:
            resized_gray = cv2.resize(gray, (previous_gray.shape[1], previous_gray.shape[0]))
            motion_score = float(np.mean(cv2.absdiff(previous_gray, resized_gray)))
            motion_scores.append(motion_score)
        previous_gray = gray

        issue_titles = [title for title, _ in advanced["issues"]]
        results.append({
            "Frame": int(frame_index),
            "Time (s)": round(int(frame_index) / fps, 2) if fps and fps > 0 else None,
            "Brightness": round(advanced["brightness"], 2),
            "Contrast": round(advanced["contrast"], 2),
            "Sharpness": round(advanced["sharpness"], 2),
            "Near-black (%)": round(advanced["dark_pixels"], 2),
            "Near-white (%)": round(advanced["bright_pixels"], 2),
            "Edge density (%)": round(advanced["edge_density"], 2),
            "Noise": round(advanced["noise_estimate"], 2),
            "Color cast": round(advanced["color_cast"], 2),
            "Motion": round(motion_score, 2),
            "Quality": advanced["quality_score"],
            "Findings": ", ".join(issue_titles) if issue_titles else "No warning",
        })

    if not results:
        return None

    brightness_values = [row["Brightness"] for row in results]
    contrast_values = [row["Contrast"] for row in results]
    sharpness_values = [row["Sharpness"] for row in results]
    quality_values = [row["Quality"] for row in results]

    duration = frame_count / fps if fps and fps > 0 else None
    findings = []
    for row in results:
        if row["Findings"] != "No warning":
            for finding in row["Findings"].split(", "):
                if finding not in findings:
                    findings.append(finding)

    return {
        "rows": results,
        "duration": duration,
        "avg_brightness": float(np.mean(brightness_values)),
        "avg_contrast": float(np.mean(contrast_values)),
        "avg_sharpness": float(np.mean(sharpness_values)),
        "avg_quality": int(round(np.mean(quality_values))),
        "brightness_flicker": float(np.std(brightness_values)),
        "quality_range": int(max(quality_values) - min(quality_values)),
        "avg_motion": float(np.mean(motion_scores)) if motion_scores else 0.0,
        "findings": findings,
    }


def show_hero(kicker, title, subtitle):
    st.markdown(
        f'<div class="hero"><div class="hero-kicker">{kicker}</div>'
        f'<div class="hero-title">{title}</div>'
        f'<div class="hero-sub">{subtitle}</div></div>',
        unsafe_allow_html=True,
    )

# ---------- Dashboard ----------
if page == "Dashboard":
    show_hero(
        "SMART MEDIA QUALITY WORKSPACE",
        "AI Editing Error Detector",
        "Upload, inspect and review common photo and video quality issues in one place.",
    )
    st.subheader("Choose an analysis")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("""
        <div class="feature-card">
            <div class="feature-icon">📷</div>
            <div class="feature-title">Photo Analysis</div>
            <div class="feature-desc">Check image brightness, contrast and sharpness,
            then review potential quality warnings.</div>
            <span class="tag">IMAGE QUALITY</span>
        </div>
        """, unsafe_allow_html=True)
        st.button(
            "Open Photo Analysis →",
            key="open_photo",
            use_container_width=True,
            on_click=set_page,
            args=("Photo Analysis",),
        )
    with c2:
        st.markdown("""
        <div class="feature-card">
            <div class="feature-icon">🎥</div>
            <div class="feature-title">Video Analysis</div>
            <div class="feature-desc">Inspect selected video frames and review
            frame-level brightness, contrast, sharpness and warnings.</div>
            <span class="tag">SAMPLED FRAME CHECK</span>
        </div>
        """, unsafe_allow_html=True)
        st.button(
            "Open Video Analysis →",
            key="open_video",
            use_container_width=True,
            on_click=set_page,
            args=("Video Analysis",),
        )
    st.divider()
    st.subheader("Current project capabilities")
    a, b, c = st.columns(3)
    a.metric("Photo checks", "3", help="Brightness, contrast and sharpness.")
    b.metric("Video frame sampling", "Up to 10", help="The current implementation samples up to 10 frames.")
    c.metric("Audio / transitions", "Not checked", help="These checks are not implemented yet.")
    st.info("Note: This dashboard does not display invented analysis totals. Results appear after you upload and analyze media.")
    st.markdown('<div class="small-note">Current analysis uses rule-based image quality checks. It is not yet a complete AI judgment of every editing issue.</div>', unsafe_allow_html=True)

# Support dashboard buttons while keeping sidebar navigation
elif page == "Photo Analysis":
    show_hero("ADVANCED IMAGE INSPECTION", "Photo Analysis", "Inspect exposure, detail, color balance, clipping and possible noise.")
    uploaded_file = st.file_uploader("Upload a photo", type=["jpg", "jpeg", "png"], key="photo_upload")
    if uploaded_file:
        try:
            image = Image.open(uploaded_file).convert("RGB")
            left, right = st.columns([1.05, 1])
            with left:
                st.image(image, caption="Uploaded photo", use_container_width=True)
            with right:
                st.markdown("### What this scan checks")
                st.markdown("- Exposure and tonal contrast\n- Sharpness and edge detail\n- Shadow / highlight clipping\n- RGB balance and possible color cast\n- A basic high-frequency noise estimate")
                st.caption("These are explainable computer-vision measurements, not proof that an image was edited or manipulated.")

            if st.button("Run Advanced Photo Analysis", key="analyze_photo"):
                with st.spinner("Analyzing image quality..."):
                    report = analyze_photo_advanced(image)
                st.session_state["latest_photo_report"] = report

            report = st.session_state.get("latest_photo_report")
            if report is not None:
                st.divider()
                st.subheader("Advanced Analysis Report")
                q1, q2, q3, q4 = st.columns(4)
                q1.metric("Quality Indicator", f"{report['quality_score']}/100", help="A transparent heuristic indicator, not an AI confidence score.")
                q2.metric("Brightness", f"{report['brightness']:.2f}")
                q3.metric("Contrast", f"{report['contrast']:.2f}")
                q4.metric("Sharpness", f"{report['sharpness']:.2f}")

                st.markdown("### Exposure and detail diagnostics")
                d1, d2, d3 = st.columns(3)
                d1.metric("Near-black pixels", f"{report['dark_pixels']:.2f}%")
                d2.metric("Near-white pixels", f"{report['bright_pixels']:.2f}%")
                d3.metric("Edge density", f"{report['edge_density']:.2f}%")
                d4, d5, d6 = st.columns(3)
                d4.metric("Noise estimate", f"{report['noise_estimate']:.2f}")
                d5.metric("Color cast spread", f"{report['color_cast']:.2f}")
                d6.metric("RGB means", f"{report['red_mean']:.0f} / {report['green_mean']:.0f} / {report['blue_mean']:.0f}", help="Average red / green / blue channel values.")

                st.markdown("### RGB intensity histogram")
                st.line_chart(report["histogram"], use_container_width=True)

                st.markdown("### Findings and recommendations")
                if report["issues"]:
                    for title, detail in report["issues"]:
                        st.warning(f"{title}: {detail}")
                else:
                    st.success("No warning was triggered by the current heuristic checks. This does not guarantee that the image is free of editing errors.")

                export_rows = [
                    {"Metric": "Quality indicator (heuristic)", "Value": report["quality_score"]},
                    {"Metric": "Brightness", "Value": round(report["brightness"], 3)},
                    {"Metric": "Contrast", "Value": round(report["contrast"], 3)},
                    {"Metric": "Sharpness (Laplacian variance)", "Value": round(report["sharpness"], 3)},
                    {"Metric": "Near-black pixels (%)", "Value": round(report["dark_pixels"], 3)},
                    {"Metric": "Near-white pixels (%)", "Value": round(report["bright_pixels"], 3)},
                    {"Metric": "Edge density (%)", "Value": round(report["edge_density"], 3)},
                    {"Metric": "Noise estimate", "Value": round(report["noise_estimate"], 3)},
                    {"Metric": "Color cast spread", "Value": round(report["color_cast"], 3)},
                ]
                export_df = pd.DataFrame(export_rows)
                st.download_button(
                    "Download Photo Report (CSV)",
                    data=export_df.to_csv(index=False).encode("utf-8"),
                    file_name="photo_analysis_report.csv",
                    mime="text/csv",
                    key="download_photo_report",
                )
                st.caption("Thresholds are initial heuristics and should be validated on a diverse image test set before presenting them as reliable detection results.")
        except Exception as exc:
            st.error(f"Could not process this image: {exc}")

# ---------- Video Analysis ----------
elif page == "Video Analysis":
    show_hero("ADVANCED VIDEO INSPECTION", "Video Analysis", "Inspect sampled frames for quality, clipping, noise, motion and temporal consistency.")
    uploaded_video = st.file_uploader("Upload a video", type=["mp4", "mov", "avi"], key="video_upload")
    if uploaded_video:
        st.video(uploaded_video)
        if st.button("Analyze Video", key="analyze_video"):
            video_path = None
            cap = None
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp_file:
                    temp_file.write(uploaded_video.getbuffer())
                    video_path = temp_file.name

                cap = cv2.VideoCapture(video_path)
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                fps = cap.get(cv2.CAP_PROP_FPS)

                if frame_count <= 0:
                    st.error("The video could not be read. Try another supported video file.")
                else:
                    sample_indices = np.linspace(
                        0, frame_count - 1, num=min(10, frame_count), dtype=int
                    )
                    report = analyze_video_frames(cap, frame_count, fps, sample_indices)
                    st.subheader("Video Overview")
                    v1, v2, v3, v4 = st.columns(4)
                    v1.metric("Total Frames", f"{frame_count:,}")
                    v2.metric("FPS", f"{fps:.2f}" if fps and fps > 0 else "Unknown")
                    v3.metric("Duration", f"{report['duration']:.2f}s" if report and report["duration"] is not None else "Unknown")
                    v4.metric("Frames Analyzed", len(report["rows"]) if report else 0)

                    st.subheader("Video Analysis Report")
                    if report:
                        q1, q2, q3, q4 = st.columns(4)
                        q1.metric("Average Quality", f"{report['avg_quality']}/100")
                        q2.metric("Brightness Flicker", f"{report['brightness_flicker']:.2f}")
                        q3.metric("Average Motion", f"{report['avg_motion']:.2f}")
                        q4.metric("Quality Range", f"{report['quality_range']}")

                        d1, d2, d3 = st.columns(3)
                        d1.metric("Average Brightness", f"{report['avg_brightness']:.2f}")
                        d2.metric("Average Contrast", f"{report['avg_contrast']:.2f}")
                        d3.metric("Average Sharpness", f"{report['avg_sharpness']:.2f}")

                        st.markdown("### Findings")
                        if report["findings"]:
                            for finding in report["findings"]:
                                st.warning(f"Detected across sampled frames: {finding}")
                        else:
                            st.success("No warning was triggered by the current sampled-frame heuristics.")

                        df = pd.DataFrame(report["rows"])
                        st.dataframe(df, use_container_width=True, hide_index=True)
                        st.download_button(
                            "Download report as CSV",
                            data=df.to_csv(index=False).encode("utf-8"),
                            file_name="video_analysis_report.csv",
                            mime="text/csv",
                        )
                        st.caption("Thresholds are heuristic indicators and should be validated on a diverse video test set.")
                    else:
                        st.warning("No frames could be analyzed from this video.")
                    st.info("This version analyzes up to 10 representative frames for visual quality and temporal consistency. It does not detect audio issues, scene transitions or every editing mistake.")
            except Exception as exc:
                st.error(f"Video analysis failed: {exc}")
            finally:
                if cap is not None:
                    cap.release()
                if video_path and os.path.exists(video_path):
                    os.remove(video_path)

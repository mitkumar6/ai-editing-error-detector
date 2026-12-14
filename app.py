import streamlit as st

from ai_creation_page import render_ai_creation_coming_soon
from analysis_pages import render_photo_analysis, render_video_analysis
from authentication import (
    forgot_password_page,
    initialize_auth,
    login_page,
    register_page,
)
from dashboard_page import render_dashboard
from editing_pages import render_photo_editor, render_video_editor
from ui_components import apply_theme

st.set_page_config(
    page_title="AI Editing Error Detector",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)
initialize_auth()

if not st.session_state.logged_in:
    st.caption(
        "Demo workspace authentication; accounts are stored in a local SQLite database. "
        "This is not a substitute for managed production authentication."
    )
    if st.session_state.auth_page == "Register":
        register_page()
    elif st.session_state.auth_page == "Forgot Password":
        forgot_password_page()
    else:
        login_page()
    st.stop()

if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    for key in (
        "username",
        "_otp_pepper",
        "latest_photo_report",
        "edited_video_result",
        "ai_creation_result",
        "ai_creation_mode",
        "ai_creation_prompt",
        "ai_creation_reference",
        "ai_video_duration",
        "ai_video_resolution",
        "ai_creation_consent",
        "photo_upload",
        "photo_editor_upload",
        "video_upload",
        "video_editor_upload",
        "photo_edit_mode",
        "video_edit_mode",
        "photo_auto_resolution",
        "video_auto_resolution",
        "video_edit_brightness",
        "video_edit_contrast",
        "video_edit_saturation",
    ):
        st.session_state.pop(key, None)
    st.session_state.password_reset = {
        "requested": False,
        "username": None,
        "otp_hash": None,
        "expires_at": 0,
        "attempts": 0,
        "sent_at": 0,
    }
    st.rerun()

apply_theme()


def set_page(target):
    if target in {"Photo Editor", "Video Editor"}:
        st.session_state["nav"] = "Professional Editing"
        st.session_state["editor_nav"] = target
    else:
        st.session_state["nav"] = target


with st.sidebar:
    st.markdown("## 🎬 AI Detector")
    st.caption("Media quality workspace")
    st.divider()
    workspace_pages = [
        "Dashboard",
        "Photo Analysis",
        "Video Analysis",
        "Professional Editing",
        "AI Creation",
    ]
    if "nav" not in st.session_state:
        st.session_state["nav"] = "Dashboard"
    if st.session_state["nav"] in {"Photo Editor", "Video Editor"}:
        st.session_state["editor_nav"] = st.session_state["nav"]
        st.session_state["nav"] = "Professional Editing"
    elif st.session_state["nav"] not in workspace_pages:
        st.session_state["nav"] = "Dashboard"
    page = st.radio("WORKSPACE", workspace_pages, key="nav")
    if page == "Professional Editing":
        st.markdown("**PROFESSIONAL EDITING**")
        page = st.radio(
            "Choose editor",
            ["Photo Editor", "Video Editor"],
            key="editor_nav",
        )
    st.markdown("---")
    st.caption("")

if page == "Dashboard":
    render_dashboard(set_page)
elif page == "Photo Analysis":
    render_photo_analysis()
elif page == "Video Analysis":
    render_video_analysis()
elif page == "Photo Editor":
    render_photo_editor()
elif page == "Video Editor":
    render_video_editor()
elif page == "AI Creation":
    render_ai_creation_coming_soon(set_page)

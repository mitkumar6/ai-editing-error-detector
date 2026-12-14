import streamlit as st

from ui_components import show_hero


def render_dashboard(set_page):
    show_hero(
        "SMART MEDIA QUALITY WORKSPACE",
        "AI Editing Error Detector",
        "Upload, inspect and review common photo and video quality issues in one place.",
    )
    st.subheader("Choose a workspace")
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
    st.subheader("AI Creation Studio")
    st.markdown("""
    <div class="feature-card">
        <div class="feature-icon">✨</div>
        <div class="feature-title">Create with AI</div>
        <div class="feature-desc">Generate a photo from a prompt, create a short video,
        or animate a photo with a text prompt.</div>
        <span class="tag">OPTIONAL GEMINI API</span>
    </div>
    """, unsafe_allow_html=True)
    st.button(
        "Open AI Creation Studio →",
        key="open_ai_creation",
        on_click=set_page,
        args=("AI Creation",),
    )
    st.caption(
        "AI generation stays disabled until the API key, spending approval, and daily request limit are configured."
    )
    st.divider()
    st.subheader("Professional Editing")
    e1, e2 = st.columns(2, gap="large")
    with e1:
        st.markdown("""
        <div class="feature-card">
            <div class="feature-icon">🖼️</div>
            <div class="feature-title">Professional Photo Editing</div>
            <div class="feature-desc">Crop, rotate, add filters, text, and stickers,
            then export your edited photo.</div>
            <span class="tag">PHOTO CREATION TOOLS</span>
        </div>
        """, unsafe_allow_html=True)
        st.button(
            "Open Photo Editor →",
            key="open_photo_editor",
            use_container_width=True,
            on_click=set_page,
            args=("Photo Editor",),
        )
    with e2:
        st.markdown("""
        <div class="feature-card">
            <div class="feature-icon">🎞️</div>
            <div class="feature-title">Professional Video Editing</div>
            <div class="feature-desc">Trim and split clips, adjust speed, add transitions
            and text, preserve source audio, and export an MP4.</div>
            <span class="tag">MULTI-CLIP TIMELINE</span>
        </div>
        """, unsafe_allow_html=True)
        st.button(
            "Open Video Editor →",
            key="open_video_editor",
            use_container_width=True,
            on_click=set_page,
            args=("Video Editor",),
        )
    st.divider()
    st.subheader("Current project capabilities")
    a, b, c = st.columns(3)
    a.metric("Photo checks", "3", help="Brightness, contrast and sharpness.")
    b.metric("Video frame sampling", "Up to 10", help="The current implementation samples up to 10 frames.")
    c.metric("Audio / transitions", "Not checked", help="These checks are not implemented yet.")
    st.info("Analysis results and editing previews are generated from the media you upload.")
    st.markdown('<div class="small-note">Current analysis uses rule-based image quality checks. It is not yet a complete AI judgment of every editing issue.</div>', unsafe_allow_html=True)

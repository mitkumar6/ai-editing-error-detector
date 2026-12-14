import sqlite3

import httpx2
from google.genai._gaos.errors import GenAiError
from google.genai.errors import APIError
import streamlit as st

from ai_generation import (
    MAX_PROMPT_CHARS,
    MAX_REFERENCE_IMAGE_BYTES,
    VIDEO_DURATIONS,
    VIDEO_RESOLUTIONS,
    generate_image,
    generate_video,
    generation_daily_limit,
    generation_budget_is_approved,
    generation_has_api_key,
    generation_is_enabled,
    prepare_reference_image,
)
from media_processing import load_uploaded_image
from ui_components import show_hero


def render_ai_creation_coming_soon(set_page):
    st.markdown(
        """
        <style>
        .ai-studio-hero {
            position: relative;
            overflow: hidden;
            padding: 30px;
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 24px;
            background:
                radial-gradient(circle at 88% 18%, rgba(56, 189, 248, 0.2), transparent 30%),
                radial-gradient(circle at 72% 100%, rgba(168, 85, 247, 0.22), transparent 42%),
                linear-gradient(135deg, #121b36, #111329 72%);
            margin: 4px 0 22px;
        }
        .ai-studio-topline {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            color: #a5b4fc;
            font-size: 0.76rem;
            font-weight: 700;
            letter-spacing: 0.14em;
        }
        .ai-studio-badge {
            border: 1px solid rgba(196, 181, 253, 0.38);
            border-radius: 999px;
            padding: 6px 11px;
            color: #ddd6fe;
            background: rgba(139, 92, 246, 0.13);
            letter-spacing: 0.06em;
        }
        .ai-studio-title {
            margin: 24px 0 10px;
            color: #f8fafc;
            font-size: clamp(2rem, 5vw, 3.5rem);
            font-weight: 800;
            line-height: 1.08;
        }
        .ai-studio-title span {
            color: #a5b4fc;
        }
        .ai-studio-description {
            max-width: 650px;
            margin: 0;
            color: #cbd5e1;
            font-size: 1.04rem;
            line-height: 1.65;
        }
        .ai-studio-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px;
            margin: 18px 0 24px;
        }
        .ai-studio-card {
            min-height: 185px;
            padding: 20px;
            border: 1px solid rgba(148, 163, 184, 0.2);
            border-radius: 18px;
            background: linear-gradient(155deg, rgba(30, 41, 70, 0.82), rgba(15, 23, 42, 0.74));
        }
        .ai-studio-card-icon {
            margin-bottom: 14px;
            font-size: 1.6rem;
        }
        .ai-studio-card-label {
            color: #a5b4fc;
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.12em;
        }
        .ai-studio-card h3 {
            margin: 7px 0;
            color: #f8fafc;
            font-size: 1.08rem;
        }
        .ai-studio-card p {
            margin: 0;
            color: #cbd5e1;
            font-size: 0.92rem;
            line-height: 1.5;
        }
        .ai-studio-flow {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 10px;
            padding: 16px 18px;
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 16px;
            background: rgba(15, 23, 42, 0.55);
            color: #dbeafe;
        }
        .ai-studio-flow-label {
            margin-right: 8px;
            color: #94a3b8;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.12em;
        }
        .ai-studio-step {
            padding: 7px 11px;
            border: 1px solid rgba(129, 140, 248, 0.22);
            border-radius: 999px;
            background: rgba(99, 102, 241, 0.1);
            font-size: 0.86rem;
        }
        @media (max-width: 760px) {
            .ai-studio-hero { padding: 23px; }
            .ai-studio-grid { grid-template-columns: 1fr; }
            .ai-studio-card { min-height: auto; }
        }
        </style>
        <section class="ai-studio-hero">
            <div class="ai-studio-topline">
                <span>AI CREATION STUDIO</span>
                <span class="ai-studio-badge">COMING SOON</span>
            </div>
            <h1 class="ai-studio-title">Your ideas,<br><span>in motion.</span></h1>
            <p class="ai-studio-description">
                A creative space for turning prompts and photos into something new is
                being prepared. Here is a preview of what is planned.
            </p>
        </section>
        <div class="ai-studio-grid">
            <article class="ai-studio-card">
                <div class="ai-studio-card-icon">✨</div>
                <div class="ai-studio-card-label">01 / IMAGINE</div>
                <h3>Prompt to image</h3>
                <p>Shape a written idea into a polished visual concept.</p>
            </article>
            <article class="ai-studio-card">
                <div class="ai-studio-card-icon">🎬</div>
                <div class="ai-studio-card-label">02 / CREATE</div>
                <h3>Prompt to video</h3>
                <p>Bring a scene description to life as a short video.</p>
            </article>
            <article class="ai-studio-card">
                <div class="ai-studio-card-icon">🖼️</div>
                <div class="ai-studio-card-label">03 / ANIMATE</div>
                <h3>Animate a photo</h3>
                <p>Add movement to a still photo with a text prompt.</p>
            </article>
        </div>
        <div class="ai-studio-flow">
            <span class="ai-studio-flow-label">PLANNED WORKFLOW</span>
            <span class="ai-studio-step">Describe an idea</span>
            <span aria-hidden="true">→</span>
            <span class="ai-studio-step">Create a draft</span>
            <span aria-hidden="true">→</span>
            <span class="ai-studio-step">Review and refine</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.info(
        "AI generation is temporarily unavailable. This page does not send prompts "
        "or photos to Google."
    )

    st.divider()
    st.subheader("Explore what you can do now")
    action_columns = st.columns(3, gap="medium")
    actions = (
        ("Photo Analysis", "Check brightness, contrast and sharpness."),
        ("Video Analysis", "Review sampled frames for quality issues."),
        ("Professional Editing", "Adjust photos or videos and export them."),
    )
    for index, (column, (page, description)) in enumerate(
        zip(action_columns, actions)
    ):
        with column:
            st.write(description)
            st.button(
                f"Open {page} →",
                key=f"ai_coming_soon_open_{index}",
                use_container_width=True,
                on_click=set_page,
                args=(page,),
            )


def _show_result():
    result = st.session_state.get("ai_creation_result")
    if not result:
        return
    st.divider()
    st.subheader("Generated result")
    if result["kind"] == "image":
        st.image(result["data"], caption="AI-generated image", width="stretch")
        st.download_button(
            "Download generated image (PNG)",
            data=result["data"],
            file_name="ai_generated_image.png",
            mime="image/png",
            key="download_ai_created_image",
        )
    else:
        st.video(result["data"])
        st.download_button(
            "Download generated video (MP4)",
            data=result["data"],
            file_name="ai_generated_video.mp4",
            mime="video/mp4",
            key="download_ai_created_video",
        )
    if st.button("Clear generated result", key="clear_ai_creation_result"):
        st.session_state.pop("ai_creation_result", None)
        st.rerun()


def render_ai_creation():
    show_hero(
        "AI CREATION STUDIO",
        "Create a photo or video",
        "Describe what you want, then generate an image or a short video from a prompt or reference photo.",
    )
    st.warning(
        "Prompts and reference photos are sent to Google Gemini. Use only media you have "
        "permission to use, and avoid confidential or sensitive photos. Google AI Studio's "
        "free tier may use submitted content to improve Google products; review its current "
        "data terms before enabling generation. Requests use store=False where supported."
    )

    enabled = generation_is_enabled()
    budget_approved = generation_budget_is_approved()
    has_api_key = generation_has_api_key()
    try:
        daily_limit = generation_daily_limit()
        valid_daily_limit = True
    except RuntimeError as exc:
        daily_limit = 0
        valid_daily_limit = False
        st.error(f"Invalid AI generation limit: {exc}")
    if not enabled:
        st.info(
            "Generation is disabled by default. It makes no API calls until you add "
            "GEMINI_API_KEY, configure a daily request limit, approve the provider budget, "
            "and set AI_GENERATION_ENABLED = true in Streamlit secrets."
        )
    elif not budget_approved:
        st.info(
            "No generation calls are allowed until you configure a provider spending limit "
            "and set AI_GENERATION_BUDGET_APPROVED = true in Streamlit secrets."
        )
    elif not has_api_key:
        st.error("AI generation is enabled but GEMINI_API_KEY is missing from Streamlit secrets.")
    elif not daily_limit:
        st.info(
            "No generation calls are allowed until you configure a positive "
            "AI_GENERATION_MAX_DAILY_REQUESTS limit."
        )
    else:
        st.success(
            f"AI generation is configured with a global limit of {daily_limit} requests per UTC day. "
            "This is not a dollar cap."
        )

    mode = st.radio(
        "Creation mode",
        ["Photo from prompt", "Video from prompt", "Animate a photo"],
        horizontal=True,
        key="ai_creation_mode",
    )
    if mode == "Photo from prompt":
        prompt_hint = "Describe the photo you want to create."
    elif mode == "Animate a photo":
        prompt_hint = "Describe the motion and scene changes for your photo."
    else:
        prompt_hint = "Describe the scene, subject movement, camera motion, and mood."
    prompt = st.text_area(
        "Your prompt",
        placeholder=prompt_hint,
        max_chars=MAX_PROMPT_CHARS,
        key="ai_creation_prompt",
    )

    reference_file = None
    reference_valid = True
    if mode == "Animate a photo":
        reference_file = st.file_uploader(
            "Reference photo (JPG or PNG, up to 10 MB)",
            type=["jpg", "jpeg", "png"],
            key="ai_creation_reference",
            max_upload_size=MAX_REFERENCE_IMAGE_BYTES // (1024 * 1024),
        )
        if reference_file is not None:
            try:
                reference_file.seek(0)
                reference_image = load_uploaded_image(reference_file)
                st.image(reference_image, caption="Photo to animate", width="stretch")
            except (ValueError, RuntimeError) as exc:
                st.error(f"Could not use this reference photo: {exc}")
                reference_valid = False
        else:
            reference_valid = False

    duration = 3
    resolution = "360p"
    if mode in {"Video from prompt", "Animate a photo"}:
        duration = st.selectbox(
            "Video duration",
            VIDEO_DURATIONS,
            format_func=lambda seconds: f"{seconds} seconds",
            key="ai_video_duration",
        )
        resolution = st.selectbox(
            "Video resolution",
            VIDEO_RESOLUTIONS,
            key="ai_video_resolution",
        )
        st.caption(
            "Gemini Omni video generation is paid-tier only. Shorter clips and lower "
            "resolutions generally cost less; check current provider pricing and your "
            "spending limit before each generation."
        )

    consent = st.checkbox(
        "I understand generation sends my prompt and any reference photo to Google Gemini, "
        "and I have the rights to use the submitted material.",
        key="ai_creation_consent",
    )
    ready = (
        enabled
        and budget_approved
        and has_api_key
        and daily_limit > 0
        and valid_daily_limit
        and consent
        and bool(prompt.strip())
        and reference_valid
    )
    if st.button(
        "Generate",
        type="primary",
        disabled=not ready,
        key="generate_ai_media",
    ):
        try:
            with st.spinner("Generating media with Gemini. This may take a few minutes..."):
                if mode == "Photo from prompt":
                    generated = generate_image(prompt)
                    result = {"kind": "image", "data": generated}
                else:
                    reference = (
                        prepare_reference_image(reference_file)
                        if mode == "Animate a photo"
                        else None
                    )
                    generated = generate_video(
                        prompt,
                        reference_image=reference,
                        duration=duration,
                        resolution=resolution,
                    )
                    result = {"kind": "video", "data": generated}
            st.session_state["ai_creation_result"] = result
            st.success("Generation complete.")
        except (
            APIError,
            GenAiError,
            httpx2.RequestError,
            RuntimeError,
            ValueError,
            OSError,
        ) as exc:
            st.error(f"Generation failed: {exc}")
        except sqlite3.Error:
            st.error(
                "Could not enforce the daily generation limit. No generation request was sent."
            )

    _show_result()

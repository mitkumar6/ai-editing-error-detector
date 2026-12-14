import os
import tempfile

import cv2
import numpy as np
import pandas as pd
import streamlit as st

from media_processing import (
    MAX_UPLOAD_SIZE_BYTES,
    MAX_UPLOAD_SIZE_MB,
    analyze_photo_advanced,
    analyze_video_frames,
    load_uploaded_image,
    validate_video_capture,
)
from ui_components import show_hero


def render_photo_analysis():
    show_hero("ADVANCED IMAGE INSPECTION", "Photo Analysis", "Inspect exposure, detail, color balance, clipping and possible noise.")
    uploaded_file = st.file_uploader(
        "Upload a photo",
        type=["jpg", "jpeg", "png"],
        key="photo_upload",
        max_upload_size=MAX_UPLOAD_SIZE_MB,
    )
    if uploaded_file:
        try:
            image = load_uploaded_image(uploaded_file)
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
        except (ValueError, RuntimeError) as exc:
            st.error(f"Could not process this image: {exc}")
        except (OSError, cv2.error):
            st.error("Could not process this image. Check that the file is intact and supported.")


def render_video_analysis():
    show_hero("ADVANCED VIDEO INSPECTION", "Video Analysis", "Inspect sampled frames for quality, clipping, noise, motion and temporal consistency.")
    uploaded_video = st.file_uploader(
        "Upload a video",
        type=["mp4", "mov", "avi"],
        key="video_upload",
        max_upload_size=MAX_UPLOAD_SIZE_MB,
    )
    if uploaded_video and uploaded_video.size > MAX_UPLOAD_SIZE_BYTES:
        st.error(f"Video exceeds the {MAX_UPLOAD_SIZE_MB} MB upload limit.")
        uploaded_video = None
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
                _, _, fps, frame_count = validate_video_capture(cap)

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
            except (ValueError, RuntimeError) as exc:
                st.error(f"Video analysis failed: {exc}")
            except (OSError, cv2.error):
                st.error("Video analysis failed. Check that the file is intact and supported.")
            finally:
                if cap is not None:
                    cap.release()
                if video_path and os.path.exists(video_path):
                    os.remove(video_path)

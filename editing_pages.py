import hashlib
import math
import textwrap
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import streamlit as st
from PIL import Image, ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from media_processing import (
    MAX_TIMELINE_CLIPS,
    MAX_VIDEO_DURATION_SECONDS,
    MAX_VIDEO_FRAMES,
    MAX_VIDEO_PIXELS,
    MAX_UPLOAD_SIZE_BYTES,
    MAX_UPLOAD_SIZE_MB,
    apply_camera_pro_look,
    export_timeline_video,
    get_target_dimensions,
    load_edit_font,
    load_uploaded_image,
    probe_video_bytes,
    suggest_photo_adjustments,
)
from ui_components import show_hero


def _format_video_time(duration_seconds):
    centiseconds = max(0, round(float(duration_seconds) * 100))
    total_seconds, centiseconds = divmod(centiseconds, 100)
    minutes, second_value = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{second_value:02d}.{centiseconds:02d}"
    return f"{minutes:02d}:{second_value:02d}.{centiseconds:02d}"


def _apply_photo_filter(image, filter_name):
    alpha = image.getchannel("A") if image.mode == "RGBA" else None
    result = image.convert("RGB")
    if filter_name == "Vivid":
        result = ImageEnhance.Color(result).enhance(1.3)
        result = ImageEnhance.Contrast(result).enhance(1.08)
    elif filter_name == "Warm":
        tint = Image.new("RGB", result.size, (255, 170, 95))
        result = Image.blend(result, tint, 0.12)
    elif filter_name == "Cool":
        tint = Image.new("RGB", result.size, (90, 155, 255))
        result = Image.blend(result, tint, 0.1)
    elif filter_name == "Vintage":
        result = ImageOps.colorize(
            ImageOps.grayscale(result),
            black=(38, 31, 26),
            white=(245, 220, 176),
        )
        result = ImageEnhance.Contrast(result).enhance(0.9)
    elif filter_name == "Black & white":
        result = ImageOps.grayscale(result).convert("RGB")
    if alpha is not None:
        result.putalpha(alpha)
    return result


def _crop_and_rotate_photo(image, rotation, aspect, focus_x, focus_y):
    if rotation:
        image = image.rotate(-rotation, expand=True)
    ratios = {
        "Square (1:1)": 1.0,
        "Portrait (4:5)": 4 / 5,
        "Landscape (16:9)": 16 / 9,
    }
    target_ratio = ratios.get(aspect)
    if target_ratio is None:
        return image

    width, height = image.size
    if width / height > target_ratio:
        crop_width = max(1, round(height * target_ratio))
        crop_height = height
    else:
        crop_width = width
        crop_height = max(1, round(width / target_ratio))
    left = round((width - crop_width) * focus_x / 100)
    top = round((height - crop_height) * focus_y / 100)
    return image.crop((left, top, left + crop_width, top + crop_height))


def _add_photo_text(image, text, color, size, position):
    if not text.strip():
        return image
    if len(text) > 160:
        raise ValueError("Text overlay must be 160 characters or fewer.")

    result = image.convert("RGBA")
    draw = ImageDraw.Draw(result)
    font = load_edit_font(size)
    line_width = max(8, int(result.width / max(size * 0.6, 1)))
    text = "\n".join(
        textwrap.fill(line, width=line_width) for line in text.splitlines() or [text]
    )
    spacing = max(2, size // 5)
    padding = max(10, size // 3)
    try:
        bounds = draw.multiline_textbbox(
            (0, 0),
            text,
            font=font,
            spacing=spacing,
            stroke_width=max(1, size // 18),
        )
    except (UnicodeEncodeError, ValueError) as exc:
        raise ValueError("The selected system font cannot render this text.") from exc

    text_width = bounds[2] - bounds[0]
    text_height = bounds[3] - bounds[1]
    box_width = text_width + padding * 2
    box_height = text_height + padding * 2
    margin = max(16, round(min(result.size) * 0.04))
    if position == "Top":
        top = margin
    elif position == "Center":
        top = (result.height - box_height) // 2
    else:
        top = result.height - box_height - margin
    left = (result.width - box_width) // 2
    draw.rounded_rectangle(
        (left, top, left + box_width, top + box_height),
        radius=max(8, size // 4),
        fill=(0, 0, 0, 145),
    )
    draw.multiline_text(
        (left + padding, top + padding - bounds[1]),
        text,
        font=font,
        fill=ImageColor.getrgb(color) + (255,),
        spacing=spacing,
        stroke_width=max(1, size // 18),
        stroke_fill=(0, 0, 0, 210),
    )
    return result.convert("RGB")


def _add_photo_sticker(image, sticker, color, size_percent, position):
    if sticker == "None":
        return image

    result = image.convert("RGBA")
    size = max(1, min(min(result.size), round(min(result.size) * size_percent / 100)))
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    fill = ImageColor.getrgb(color) + (255,)
    outline = (255, 255, 255, 230)
    center = size / 2
    if sticker == "Star":
        points = []
        for index in range(10):
            radius = size * (0.46 if index % 2 == 0 else 0.2)
            angle = index * math.pi / 5 - math.pi / 2
            points.append((center + math.cos(angle) * radius, center + math.sin(angle) * radius))
    elif sticker == "Heart":
        draw.ellipse((size * 0.1, size * 0.08, size * 0.52, size * 0.5), fill=fill)
        draw.ellipse((size * 0.48, size * 0.08, size * 0.9, size * 0.5), fill=fill)
        points = [
            (size * 0.1, size * 0.3),
            (size * 0.9, size * 0.3),
            (center, size * 0.92),
        ]
    elif sticker == "Sparkle":
        points = [
            (center, 0),
            (size * 0.64, size * 0.36),
            (size, center),
            (size * 0.64, size * 0.64),
            (center, size),
            (size * 0.36, size * 0.64),
            (0, center),
            (size * 0.36, size * 0.36),
        ]
    else:
        points = [
            (size * 0.08, size * 0.37),
            (size * 0.63, size * 0.37),
            (size * 0.63, size * 0.12),
            (size * 0.96, size * 0.5),
            (size * 0.63, size * 0.88),
            (size * 0.63, size * 0.63),
            (size * 0.08, size * 0.63),
        ]
    draw.polygon(points, fill=fill, outline=outline, width=max(1, size // 35))

    margin = max(16, round(min(result.size) * 0.04))
    horizontal = "left" if "Left" in position else "right" if "Right" in position else "center"
    vertical = "top" if "Top" in position else "bottom" if "Bottom" in position else "center"
    left = (
        margin
        if horizontal == "left"
        else result.width - size - margin
        if horizontal == "right"
        else (result.width - size) // 2
    )
    top = (
        margin
        if vertical == "top"
        else result.height - size - margin
        if vertical == "bottom"
        else (result.height - size) // 2
    )
    result.alpha_composite(layer, (left, top))
    return result.convert("RGB")


def render_photo_editor():
    show_hero(
        "PROFESSIONAL EDITING · PHOTO",
        "Photo Editor",
        "Adjust photo color and tone, preview the result, and export at the original resolution.",
    )
    uploaded_photo = st.file_uploader(
        "Upload a photo to edit",
        type=["jpg", "jpeg", "png"],
        key="photo_editor_upload",
        max_upload_size=MAX_UPLOAD_SIZE_MB,
    )
    st.info(
        "Auto Edit adds a subtle Sony-inspired Camera Pro finish, mild sharpening, "
        "and optional 3K/4K resizing. This is a visual preset, not an official Sony profile "
        "or AI detail recovery. Manual Edit keeps the source resolution."
    )
    if uploaded_photo:
        try:
            original = load_uploaded_image(uploaded_photo)
            edit_mode = st.radio(
                "Editing mode",
                ["Auto Edit", "Manual Edit"],
                horizontal=True,
                key="photo_edit_mode",
                index=1,
            )
            target_resolution = "Original"
            if edit_mode == "Auto Edit":
                adjustments = suggest_photo_adjustments(original)
                target_resolution = st.selectbox(
                    "Auto output resolution",
                    ["3K", "4K"],
                    index=1,
                    format_func=lambda value: (
                        f"{value} ({3072 if value == '3K' else 3840} px long edge)"
                    ),
                    key="photo_auto_resolution",
                )
                st.caption(
                    "Sony-inspired Camera Pro finish with rule-based color estimates. "
                    f"Brightness ×{adjustments['brightness']:.2f}, "
                    f"contrast ×{adjustments['contrast']:.2f}, "
                    f"saturation ×{adjustments['saturation']:.2f}."
                )
            else:
                c1, c2, c3 = st.columns(3)
                adjustments = {
                    "brightness": c1.slider(
                        "Brightness", 0.0, 2.0, 1.0, 0.05, key="photo_edit_brightness"
                    ),
                    "contrast": c2.slider(
                        "Contrast", 0.0, 2.0, 1.0, 0.05, key="photo_edit_contrast"
                    ),
                    "saturation": c3.slider(
                        "Saturation", 0.0, 2.0, 1.0, 0.05, key="photo_edit_saturation"
                    ),
                }

            with st.expander("Crop and rotate", expanded=False):
                rotation = st.selectbox(
                    "Rotate",
                    [0, 90, 180, 270],
                    format_func=lambda value: {
                        0: "Original",
                        90: "90° clockwise",
                        180: "180°",
                        270: "90° counter-clockwise",
                    }[value],
                    key="photo_rotation",
                )
                crop_aspect = st.selectbox(
                    "Crop ratio",
                    [
                        "Original",
                        "Square (1:1)",
                        "Portrait (4:5)",
                        "Landscape (16:9)",
                    ],
                    key="photo_crop_aspect",
                )
                crop_x = st.slider(
                    "Horizontal crop position",
                    0,
                    100,
                    50,
                    5,
                    disabled=crop_aspect == "Original",
                    key="photo_crop_x",
                )
                crop_y = st.slider(
                    "Vertical crop position",
                    0,
                    100,
                    50,
                    5,
                    disabled=crop_aspect == "Original",
                    key="photo_crop_y",
                )

            with st.expander("Filters", expanded=False):
                photo_filter = st.selectbox(
                    "Photo filter",
                    ["None", "Vivid", "Warm", "Cool", "Vintage", "Black & white"],
                    key="photo_filter",
                )

            with st.expander("Text and stickers", expanded=False):
                overlay_text = st.text_input(
                    "Text overlay",
                    max_chars=160,
                    key="photo_overlay_text",
                )
                if overlay_text.strip():
                    text_columns = st.columns(3)
                    text_color = text_columns[0].color_picker(
                        "Text color", "#FFFFFF", key="photo_text_color"
                    )
                    text_size = text_columns[1].slider(
                        "Text size", 16, 96, 42, 2, key="photo_text_size"
                    )
                    text_position = text_columns[2].selectbox(
                        "Text position",
                        ["Top", "Center", "Bottom"],
                        key="photo_text_position",
                    )
                sticker = st.selectbox(
                    "Sticker",
                    ["None", "Star", "Heart", "Sparkle", "Arrow"],
                    key="photo_sticker",
                )
                if sticker != "None":
                    sticker_columns = st.columns(3)
                    sticker_color = sticker_columns[0].color_picker(
                        "Sticker color", "#FFD54F", key="photo_sticker_color"
                    )
                    sticker_size = sticker_columns[1].slider(
                        "Sticker size",
                        5,
                        35,
                        15,
                        key="photo_sticker_size",
                    )
                    sticker_position = sticker_columns[2].selectbox(
                        "Sticker position",
                        ["Top left", "Top right", "Center", "Bottom left", "Bottom right"],
                        key="photo_sticker_position",
                    )

            edited = ImageEnhance.Brightness(original).enhance(adjustments["brightness"])
            edited = ImageEnhance.Contrast(edited).enhance(adjustments["contrast"])
            edited = ImageEnhance.Color(edited).enhance(adjustments["saturation"])
            if edit_mode == "Auto Edit":
                edited = Image.fromarray(apply_camera_pro_look(np.asarray(edited)))
                edited = edited.filter(
                    ImageFilter.UnsharpMask(radius=1, percent=55, threshold=3)
                )
            edited = _apply_photo_filter(edited, photo_filter)
            edited = _crop_and_rotate_photo(
                edited,
                rotation,
                crop_aspect,
                crop_x,
                crop_y,
            )
            output_width, output_height = get_target_dimensions(
                edited.width,
                edited.height,
                target_resolution,
            )
            if edited.size != (output_width, output_height):
                edited = edited.resize(
                    (output_width, output_height),
                    Image.Resampling.LANCZOS,
                )
            if overlay_text.strip():
                edited = _add_photo_text(
                    edited,
                    overlay_text,
                    text_color,
                    text_size,
                    text_position,
                )
            edited = _add_photo_sticker(
                edited,
                sticker,
                sticker_color if sticker != "None" else "#FFD54F",
                sticker_size if sticker != "None" else 15,
                sticker_position if sticker != "None" else "Center",
            )

            st.caption(
                f"Input: {original.width} × {original.height} pixels · "
                f"Edited output: {output_width} × {output_height} pixels."
            )

            left, right = st.columns(2)
            left.image(original, caption="Original photo", width="stretch")
            right.image(edited, caption="Edited preview", width="stretch")

            output = BytesIO()
            edited.save(output, format="PNG")
            st.download_button(
                f"Download {edit_mode} Photo (PNG)",
                data=output.getvalue(),
                file_name=(
                    f"auto_edited_photo_{target_resolution.lower()}.png"
                    if edit_mode == "Auto Edit"
                    else "edited_photo.png"
                ),
                mime="image/png",
                key="download_edited_photo",
            )
        except (ValueError, RuntimeError) as exc:
            st.error(f"Could not edit this photo: {exc}")
        except (OSError, cv2.error):
            st.error("Could not edit this photo. Check that the file is intact and supported.")


def render_video_editor():
    show_hero(
        "PROFESSIONAL EDITING · VIDEO",
        "Video Timeline Editor",
        "Trim, arrange and style up to five clips, then export a finished video.",
    )
    st.info(
        "Set a timeline position for each clip. Source audio is preserved when present; clips "
        "without audio receive silence to keep the timeline aligned. Combined uploads and "
        "exports are limited to 200 MB, 120 seconds, 7,200 frames and 12 megapixels."
    )
    uploaded_videos = st.file_uploader(
        "Add video clips to your timeline",
        type=["mp4", "mov", "avi"],
        accept_multiple_files=True,
        key="video_editor_uploads",
        max_upload_size=MAX_UPLOAD_SIZE_MB,
    )
    if not uploaded_videos:
        return
    if len(uploaded_videos) > MAX_TIMELINE_CLIPS:
        st.error(f"Add no more than {MAX_TIMELINE_CLIPS} clips to one timeline.")
        return
    combined_size = sum(uploaded.size for uploaded in uploaded_videos)
    if combined_size > MAX_UPLOAD_SIZE_BYTES:
        st.error(
            f"Combined clips exceed the {MAX_UPLOAD_SIZE_MB} MB timeline upload limit."
        )
        return

    st.subheader("Timeline")
    st.caption("Choose the clip order, then set each clip's in/out points and speed.")
    metadata_cache = st.session_state.setdefault("video_editor_metadata_cache", {})
    segments = []
    signatures = []
    timeline_positions = []
    timeline_valid = True
    for index, uploaded in enumerate(uploaded_videos):
        video_bytes = uploaded.getvalue()
        video_signature = hashlib.sha256(video_bytes).hexdigest()
        signatures.append(video_signature)
        metadata = metadata_cache.get(video_signature)
        if metadata is None:
            try:
                metadata = probe_video_bytes(
                    video_bytes,
                    Path(uploaded.name).suffix.lower(),
                )
                metadata_cache[video_signature] = metadata
            except (ValueError, RuntimeError) as exc:
                st.error(f"Could not inspect clip {index + 1}: {exc}")
                timeline_valid = False
                continue
        duration = float(metadata["duration"])
        clip_key = f"{index}_{video_signature[:12]}"
        with st.container(border=True):
            st.markdown(f"**Clip {index + 1}: {Path(uploaded.name).name}**")
            st.caption(
                f"{metadata['width']} × {metadata['height']} · "
                f"{metadata['fps']:.2f} FPS · Duration: "
                f"{_format_video_time(duration)} ({duration:.2f} seconds)"
            )
            timeline_position = st.selectbox(
                "Timeline position",
                list(range(1, len(uploaded_videos) + 1)),
                index=index,
                key=f"video_order_{clip_key}",
            )
            start_column, end_column = st.columns(2)
            trim_start = start_column.number_input(
                "Start (seconds)",
                min_value=0.0,
                max_value=duration,
                value=0.0,
                step=0.1,
                key=f"video_trim_start_{clip_key}",
            )
            trim_end = end_column.number_input(
                "End (seconds)",
                min_value=0.0,
                max_value=duration,
                value=duration,
                step=0.1,
                key=f"video_trim_end_{clip_key}",
            )
            speed = st.select_slider(
                "Playback speed",
                options=[0.5, 0.75, 1.0, 1.25, 1.5, 2.0],
                value=1.0,
                key=f"video_speed_{clip_key}",
            )
            split_clip = st.checkbox(
                "Split this clip into two timeline segments",
                key=f"video_split_{clip_key}",
            )
            split_at = None
            if split_clip and trim_end > trim_start:
                split_at = st.number_input(
                    "Split at (seconds)",
                    min_value=trim_start,
                    max_value=trim_end,
                    value=(trim_start + trim_end) / 2,
                    step=0.1,
                    key=f"video_split_at_{clip_key}",
                )
            st.caption(
                f"Selected trim: {_format_video_time(trim_start)} – "
                f"{_format_video_time(trim_end)} "
                f"({_format_video_time(trim_end - trim_start)} total)"
            )
        if trim_end <= trim_start:
            st.error(f"Clip {index + 1}: end time must be after start time.")
            timeline_valid = False
        elif split_clip:
            if split_at is None or not trim_start < split_at < trim_end:
                st.error(f"Clip {index + 1}: split point must be inside the trim range.")
                timeline_valid = False
            else:
                for segment_start, segment_end in (
                    (trim_start, split_at),
                    (split_at, trim_end),
                ):
                    segments.append(
                        {
                            "data": video_bytes,
                            "signature": video_signature,
                            "suffix": Path(uploaded.name).suffix.lower(),
                            "trim_start": segment_start,
                            "trim_end": segment_end,
                            "speed": speed,
                            "timeline_position": timeline_position,
                            "split_order": 0 if segment_start == trim_start else 1,
                        }
                    )
        else:
            segments.append(
                {
                    "data": video_bytes,
                    "signature": video_signature,
                    "suffix": Path(uploaded.name).suffix.lower(),
                    "trim_start": trim_start,
                    "trim_end": trim_end,
                    "speed": speed,
                    "timeline_position": timeline_position,
                }
            )
        timeline_positions.append(timeline_position)

    if len(set(timeline_positions)) != len(timeline_positions):
        st.error("Give every source clip a different timeline position.")
        timeline_valid = False
    segments.sort(
        key=lambda segment: (
            segment.get("timeline_position", 0),
            segment.get("split_order", 0),
        )
    )
    if len(segments) > MAX_TIMELINE_CLIPS:
        st.error(f"Split segments count as clips; use no more than {MAX_TIMELINE_CLIPS}.")
        timeline_valid = False
    if not timeline_valid or not segments:
        return

    first_metadata = metadata_cache[segments[0]["signature"]]
    edit_mode = st.radio(
        "Editing mode",
        ["Auto Edit", "Manual Edit"],
        horizontal=True,
        key="video_edit_mode",
        index=1,
    )
    target_resolution = "Original"
    if edit_mode == "Auto Edit":
        st.caption(
            "Auto Edit estimates one color correction per clip, then applies the subtle "
            "Camera Pro visual finish. These are heuristic settings, not definitive AI judgments."
        )
        target_resolution = st.selectbox(
            "Auto output resolution",
            ["3K", "4K"],
            index=1,
            format_func=lambda value: (
                f"{value} ({3072 if value == '3K' else 3840} px long edge)"
            ),
            key="video_auto_resolution",
        )
        brightness, contrast, saturation = 0, 1.0, 1.0
    else:
        v1, v2, v3 = st.columns(3)
        brightness = v1.slider(
            "Brightness", -100, 100, 0, 5, key="video_edit_brightness"
        )
        contrast = v2.slider(
            "Contrast", 0.0, 2.0, 1.0, 0.05, key="video_edit_contrast"
        )
        saturation = v3.slider(
            "Saturation", 0.0, 2.0, 1.0, 0.05, key="video_edit_saturation"
        )

    st.subheader("Transitions")
    transition = st.selectbox(
        "Between clips",
        ["Cut", "Crossfade", "Wipe left", "Slide left"],
        disabled=len(segments) < 2,
        key="video_transition",
    )
    transition_duration = st.slider(
        "Transition duration",
        0.1,
        1.5,
        0.5,
        0.1,
        disabled=transition == "Cut" or len(segments) < 2,
        key="video_transition_duration",
    )

    with st.expander("Text overlay", expanded=False):
        video_text = st.text_input(
            "Text to show on the video",
            max_chars=160,
            key="video_overlay_text",
        )
        if video_text.strip():
            text_columns = st.columns(3)
            video_text_color = text_columns[0].color_picker(
                "Text color", "#FFFFFF", key="video_text_color"
            )
            video_text_size = text_columns[1].slider(
                "Text size (% of frame height)",
                3,
                12,
                6,
                key="video_text_size",
            )
            video_text_position = text_columns[2].selectbox(
                "Text position",
                ["Top", "Center", "Bottom"],
                key="video_text_position",
            )
        else:
            video_text_color = "#FFFFFF"
            video_text_size = 6
            video_text_position = "Bottom"

    durations = [
        (segment["trim_end"] - segment["trim_start"]) / segment["speed"]
        for segment in segments
    ]
    estimated_duration = sum(durations)
    if transition != "Cut" and len(segments) > 1:
        estimated_duration -= transition_duration * (len(segments) - 1)
        if any(transition_duration >= duration for duration in durations):
            st.error("Every timeline segment must be longer than the transition.")
            timeline_valid = False
    st.caption(
        f"Estimated final duration: {_format_video_time(estimated_duration)} "
        f"({estimated_duration:.2f} seconds)."
    )
    if estimated_duration <= 0 or estimated_duration > MAX_VIDEO_DURATION_SECONDS:
        st.error("The edited timeline must not exceed 120 seconds.")
        timeline_valid = False
    if first_metadata:
        output_fps = min(max(first_metadata["fps"], 1.0), 60.0)
        if math.ceil(estimated_duration * output_fps) > MAX_VIDEO_FRAMES:
            st.error("The edited timeline exceeds the safe 7,200-frame limit.")
            timeline_valid = False
        if edit_mode == "Auto Edit":
            output_width, output_height = get_target_dimensions(
                first_metadata["width"],
                first_metadata["height"],
                target_resolution,
                even=True,
            )
        else:
            output_width = first_metadata["width"] - first_metadata["width"] % 2
            output_height = first_metadata["height"] - first_metadata["height"] % 2
        if output_width < 2 or output_height < 2:
            st.error("The selected video dimensions are too small to export.")
            timeline_valid = False
        if output_width * output_height > MAX_VIDEO_PIXELS:
            st.error("The selected output exceeds the safe 12-megapixel limit.")
            timeline_valid = False

    signature = (
        tuple(signatures),
        tuple(
            (
                segment["timeline_position"],
                segment.get("split_order", 0),
                segment["trim_start"],
                segment["trim_end"],
                segment["speed"],
            )
            for segment in segments
        ),
        edit_mode,
        target_resolution,
        brightness,
        contrast,
        saturation,
        transition,
        transition_duration,
        video_text,
        video_text_color,
        video_text_size,
        video_text_position,
    )
    if st.button(
        "Export timeline",
        type="primary",
        disabled=not timeline_valid,
        key="apply_video_edits",
    ):
        st.session_state.pop("edited_video_result", None)
        try:
            with st.spinner("Processing clips, audio and transitions..."):
                (
                    edited_bytes,
                    frame_count,
                    output_fps,
                    width,
                    height,
                    duration,
                    adjustments,
                ) = export_timeline_video(
                    segments,
                    transition=transition,
                    transition_duration=transition_duration,
                    auto_adjust=edit_mode == "Auto Edit",
                    brightness=brightness,
                    contrast=contrast,
                    saturation=saturation,
                    target_resolution=target_resolution,
                    text_overlay=video_text,
                    text_color=video_text_color,
                    text_size_percent=video_text_size,
                    text_position=video_text_position,
                )
            st.session_state["edited_video_result"] = {
                "signature": signature,
                "data": edited_bytes,
                "frame_count": frame_count,
                "fps": output_fps,
                "width": width,
                "height": height,
                "duration": duration,
                "adjustments": adjustments,
            }
        except (ValueError, RuntimeError) as exc:
            st.error(f"Could not export this timeline: {exc}")
        except (OSError, cv2.error):
            st.error("Could not edit the selected clips. Check that the files are intact.")

    result = st.session_state.get("edited_video_result")
    if result and result["signature"] != signature:
        st.session_state.pop("edited_video_result", None)
        result = None
    if result:
        st.success(
            f"Exported {result['frame_count']:,} frames at "
            f"{result['width']} × {result['height']} pixels and "
            f"{result['fps']:.2f} FPS — duration "
            f"{_format_video_time(result['duration'])} "
            f"({result['duration']:.2f} seconds)."
        )
        if edit_mode == "Manual Edit":
            st.caption(
                f"Applied to all clips — brightness {brightness:+d}, "
                f"contrast ×{contrast:.2f}, saturation ×{saturation:.2f}."
            )
        else:
            st.caption("Auto Edit estimated adjustments separately for each clip.")
        st.video(result["data"])
        st.download_button(
            "Download edited timeline (MP4)",
            data=result["data"],
            file_name="edited_timeline.mp4",
            mime="video/mp4",
            key="download_edited_video",
        )

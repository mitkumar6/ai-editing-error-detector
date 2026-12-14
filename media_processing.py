import os
import subprocess
import tempfile
import textwrap
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageColor, ImageDraw, ImageFont, UnidentifiedImageError

_camera_levels = np.arange(256, dtype=np.float32) / 255
CAMERA_PRO_LUT = np.clip(
    np.rint(
        (
            _camera_levels
            + 0.15
            * (_camera_levels - 0.5)
            * (1 - 2 * np.abs(_camera_levels - 0.5))
        )
        * 255
    ),
    0,
    255,
).astype(np.uint8)

MAX_UPLOAD_SIZE_MB = 200
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024
MAX_IMAGE_PIXELS = 60_000_000
MAX_VIDEO_PIXELS = 12_000_000
MAX_VIDEO_DURATION_SECONDS = 120
MAX_VIDEO_FRAMES = 7_200
MAX_VIDEO_OUTPUT_BYTES = 200 * 1024 * 1024
MAX_TIMELINE_CLIPS = 5


def load_uploaded_image(uploaded_file):
    if uploaded_file.size > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError(f"Image exceeds the {MAX_UPLOAD_SIZE_MB} MB upload limit.")
    try:
        with Image.open(uploaded_file) as check:
            if check.format not in {"JPEG", "PNG"}:
                raise ValueError("Only JPEG and PNG image contents are supported.")
            if check.width * check.height > MAX_IMAGE_PIXELS:
                raise ValueError("Image dimensions exceed the safe 60-megapixel limit.")
            check.verify()
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as image:
            image.load()
            return image.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("The uploaded file is not a valid supported image.") from exc


def validate_video_capture(cap):
    if not cap.isOpened():
        raise ValueError("The uploaded video could not be opened.")
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    if width <= 0 or height <= 0 or frame_count <= 0:
        raise ValueError("The uploaded video has invalid dimensions or no readable frames.")
    if width * height > MAX_VIDEO_PIXELS:
        raise ValueError("Video frames exceed the safe 12-megapixel limit.")
    if frame_count > MAX_VIDEO_FRAMES:
        raise ValueError(
            "Video exceeds the safe processing limit of 120 seconds or 7,200 frames."
        )
    if np.isfinite(fps) and fps > 0 and frame_count / fps > MAX_VIDEO_DURATION_SECONDS:
        raise ValueError("Video exceeds the 120-second processing limit.")
    if not np.isfinite(fps) or fps <= 0:
        fps = 30.0
    success, _ = cap.read()
    if not success or not cap.set(cv2.CAP_PROP_POS_FRAMES, 0):
        raise ValueError("The uploaded video could not be decoded reliably.")
    return width, height, fps, frame_count


def probe_video_bytes(video_bytes, input_suffix=".mp4"):
    if len(video_bytes) > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError(f"Video exceeds the {MAX_UPLOAD_SIZE_MB} MB upload limit.")
    suffix = Path(input_suffix).suffix.lower()
    if suffix not in {".mp4", ".mov", ".avi"}:
        suffix = ".mp4"
    input_path = None
    cap = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(video_bytes)
            input_path = temp_file.name
        cap = cv2.VideoCapture(input_path)
        width, height, fps, frame_count = validate_video_capture(cap)
        return {
            "width": width,
            "height": height,
            "fps": fps,
            "frame_count": frame_count,
            "duration": frame_count / fps,
        }
    finally:
        if cap is not None:
            cap.release()
        if input_path and os.path.exists(input_path):
            os.remove(input_path)


def load_edit_font(size):
    font_paths = (
        r"C:\Windows\Fonts\Nirmala.ttf",
        r"C:\Windows\Fonts\NirmalaUI.ttf",
        r"C:\Windows\Fonts\Nirmala.ttc",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansGujarati-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    )
    layout = (
        ImageFont.Layout.RAQM
        if getattr(ImageFont.core, "HAVE_RAQM", False)
        else ImageFont.Layout.BASIC
    )
    for font_path in font_paths:
        try:
            return ImageFont.truetype(
                font_path,
                size=size,
                layout_engine=layout,
            )
        except (OSError, ValueError):
            try:
                return ImageFont.truetype(font_path, size=size)
            except (OSError, ValueError):
                continue
    return ImageFont.load_default(size=size)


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


def suggest_photo_adjustments(image):
    measurements = analyze_photo_advanced(image)
    hsv = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2HSV)
    average_saturation = float(cv2.mean(hsv)[1])
    return {
        "brightness": round(float(np.clip(128 / max(measurements["brightness"], 1), 0.7, 1.3)), 2),
        "contrast": round(float(np.clip(45 / max(measurements["contrast"], 1), 0.75, 1.35)), 2),
        "saturation": round(float(np.clip(115 / max(average_saturation, 1), 0.75, 1.25)), 2),
    }


def get_target_dimensions(width, height, target_resolution, even=False):
    if target_resolution == "Original":
        return width, height
    target_long_edge = {"3K": 3072, "4K": 3840}.get(target_resolution)
    if target_long_edge is None:
        raise ValueError("Choose Original, 3K, or 4K output resolution.")

    scale = target_long_edge / max(width, height)
    output_width = max(1, int(round(width * scale)))
    output_height = max(1, int(round(height * scale)))
    if even:
        output_width = max(2, output_width - output_width % 2)
        output_height = max(2, output_height - output_height % 2)
    return output_width, output_height


def suggest_video_adjustments(cap, frame_count):
    sample_count = min(10, frame_count) if frame_count > 0 else 1
    last_frame = max(frame_count - 1, 0)
    sample_indices = np.linspace(0, last_frame, num=sample_count, dtype=int)
    brightness_values = []
    contrast_values = []
    saturation_values = []

    for frame_index in sample_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(frame_index))
        success, frame = cap.read()
        if not success:
            continue
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        brightness_values.append(float(np.mean(gray)))
        contrast_values.append(float(np.std(gray)))
        saturation_values.append(float(cv2.mean(hsv)[1]))

    if not brightness_values:
        raise RuntimeError("Could not sample video frames for automatic adjustments.")

    return {
        "brightness": int(round(float(np.clip(128 - np.mean(brightness_values), -50, 50)))),
        "contrast": round(float(np.clip(45 / max(float(np.mean(contrast_values)), 1), 0.75, 1.35)), 2),
        "saturation": round(float(np.clip(115 / max(float(np.mean(saturation_values)), 1), 0.75, 1.25)), 2),
    }


def sharpen_video_frame(frame):
    blurred = cv2.GaussianBlur(frame, (0, 0), 1.0)
    return cv2.addWeighted(frame, 1.25, blurred, -0.25, 0)


def apply_camera_pro_look(frame):
    return cv2.LUT(frame, CAMERA_PRO_LUT)


def apply_video_adjustments(frame, brightness, contrast, saturation):
    adjusted = cv2.addWeighted(frame, contrast, frame, 0, brightness)
    hsv = cv2.cvtColor(adjusted, cv2.COLOR_BGR2HSV)
    hsv[:, :, 1] = cv2.convertScaleAbs(hsv[:, :, 1], alpha=saturation)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


def export_adjusted_video(
    video_bytes,
    input_suffix,
    brightness,
    contrast,
    saturation,
    auto_adjust=False,
    target_resolution="Original",
    trim_start=0.0,
    trim_end=None,
    playback_speed=1.0,
):
    if not np.isfinite(playback_speed) or not 0.5 <= playback_speed <= 2.0:
        raise ValueError("Playback speed must be between 0.5× and 2×.")
    input_path = None
    output_path = None
    cap = None
    writer = None
    try:
        if len(video_bytes) > MAX_UPLOAD_SIZE_BYTES:
            raise ValueError(f"Video exceeds the {MAX_UPLOAD_SIZE_MB} MB upload limit.")
        with tempfile.NamedTemporaryFile(delete=False, suffix=input_suffix) as temp_file:
            temp_file.write(video_bytes)
            input_path = temp_file.name
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp_file:
            output_path = temp_file.name

        cap = cv2.VideoCapture(input_path)
        width, height, fps, frame_count = validate_video_capture(cap)
        source_duration = frame_count / fps
        if trim_end is None:
            trim_end = source_duration
        if (
            not np.isfinite(trim_start)
            or not np.isfinite(trim_end)
            or trim_start < 0
            or trim_end <= trim_start
            or trim_end > source_duration + 1 / fps
        ):
            raise ValueError("Choose a valid clip trim range within the source video.")
        start_frame = min(frame_count - 1, round(trim_start * fps))
        end_frame = min(frame_count, round(trim_end * fps))
        if end_frame <= start_frame:
            raise ValueError("The selected trim range is shorter than one video frame.")
        selected_frames = end_frame - start_frame
        if selected_frames > MAX_VIDEO_FRAMES:
            raise ValueError("Selected clip exceeds the safe 7,200-frame limit.")
        if auto_adjust:
            adjustments = suggest_video_adjustments(
                cap, frame_count
            )
            cap.release()
            cap = cv2.VideoCapture(input_path)
            if not cap.isOpened() or not cap.set(cv2.CAP_PROP_POS_FRAMES, 0):
                raise ValueError("The uploaded video could not be reopened for export.")
        else:
            adjustments = {
                "brightness": brightness,
                "contrast": contrast,
                "saturation": saturation,
            }
        output_width, output_height = (
            get_target_dimensions(width, height, target_resolution, even=True)
            if auto_adjust
            else (width, height)
        )
        output_width -= output_width % 2
        output_height -= output_height % 2
        if output_width < 2 or output_height < 2:
            raise ValueError("The selected video dimensions are too small to export.")
        output_fps = fps * playback_speed
        if not np.isfinite(output_fps) or output_fps <= 0:
            raise ValueError("The output frame rate is invalid.")

        writer = cv2.VideoWriter(
            output_path,
            cv2.VideoWriter_fourcc(*"mp4v"),
            output_fps,
            (output_width, output_height),
        )
        if not writer.isOpened():
            raise RuntimeError("MP4 export is unavailable in this environment.")
        if start_frame and not cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame):
            raise ValueError("The selected clip start could not be decoded.")

        processed_frames = 0
        while processed_frames < selected_frames:
            success, frame = cap.read()
            if not success:
                break
            if processed_frames >= MAX_VIDEO_FRAMES:
                raise ValueError("Video exceeds the safe 7,200-frame processing limit.")
            edited_frame = apply_video_adjustments(
                frame,
                adjustments["brightness"],
                adjustments["contrast"],
                adjustments["saturation"],
            )
            if auto_adjust:
                edited_frame = apply_camera_pro_look(edited_frame)
                edited_frame = sharpen_video_frame(edited_frame)
                if (output_width, output_height) != (width, height):
                    interpolation = (
                        cv2.INTER_CUBIC
                        if output_width > width or output_height > height
                        else cv2.INTER_AREA
                    )
                    edited_frame = cv2.resize(
                        edited_frame,
                        (output_width, output_height),
                        interpolation=interpolation,
                    )
            elif (output_width, output_height) != (width, height):
                edited_frame = edited_frame[:output_height, :output_width]
            writer.write(edited_frame)
            processed_frames += 1

        if processed_frames == 0:
            raise RuntimeError("No readable frames were found in the uploaded video.")

        writer.release()
        writer = None
        cap.release()
        cap = None
        if os.path.getsize(output_path) > MAX_VIDEO_OUTPUT_BYTES:
            raise ValueError("Edited video exceeds the 200 MB export limit.")
        with open(output_path, "rb") as edited_file:
            return (
                edited_file.read(),
                processed_frames,
                output_fps,
                output_width,
                output_height,
                adjustments,
            )
    finally:
        if writer is not None:
            writer.release()
        if cap is not None:
            cap.release()
        for temp_path in (input_path, output_path):
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)


def _get_ffmpeg_executable():
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise RuntimeError(
            "Video timeline export requires the imageio-ffmpeg dependency."
        ) from exc
    return imageio_ffmpeg.get_ffmpeg_exe()


def _run_ffmpeg(ffmpeg, arguments, timeout=600):
    try:
        result = subprocess.run(
            [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", *arguments],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            "Video export exceeded the 10-minute processing limit. Try fewer or shorter clips."
        ) from exc
    if result.returncode:
        details = result.stderr.strip()
        if details:
            details = details[-1200:]
            raise RuntimeError(f"Video export failed: {details}")
        raise RuntimeError("Video export failed in FFmpeg.")


def _probe_audio_track(ffmpeg, input_path):
    try:
        result = subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                input_path,
                "-map",
                "0:a:0",
                "-vn",
                "-t",
                "0.1",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Could not inspect the source audio track in time.") from exc
    if result.returncode == 0:
        return True
    message = result.stderr.lower()
    if "matches no streams" in message or "does not contain any stream" in message:
        return False
    raise RuntimeError("Could not read the source audio track.")


def _render_video_text_overlay(text, color, size_percent, width, height, position):
    if not text.strip():
        return None
    if len(text) > 160:
        raise ValueError("Video text overlay must be 160 characters or fewer.")
    if position not in {"Top", "Center", "Bottom"}:
        raise ValueError("Choose a supported video text position.")

    font_size = max(16, round(height * size_percent / 100))
    font = load_edit_font(font_size)
    padding = max(12, font_size // 3)
    line_width = max(8, int((width - padding * 2) / max(font_size * 0.6, 1)))
    text = "\n".join(
        textwrap.fill(line, width=line_width) for line in text.splitlines() or [text]
    )
    try:
        bounds = ImageDraw.Draw(Image.new("RGBA", (1, 1))).multiline_textbbox(
            (0, 0),
            text,
            font=font,
            spacing=max(2, font_size // 5),
            stroke_width=max(1, font_size // 18),
        )
    except (UnicodeEncodeError, ValueError) as exc:
        raise ValueError("The selected system font cannot render this video text.") from exc

    text_width = bounds[2] - bounds[0]
    text_height = bounds[3] - bounds[1]
    overlay_width = min(width, max(1, text_width + padding * 2))
    overlay_height = max(1, text_height + padding * 2)
    overlay = Image.new("RGBA", (overlay_width, overlay_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rounded_rectangle(
        (0, 0, overlay_width - 1, overlay_height - 1),
        radius=max(8, font_size // 4),
        fill=(0, 0, 0, 155),
    )
    draw.multiline_text(
        (padding, padding - bounds[1]),
        text,
        font=font,
        fill=ImageColor.getrgb(color) + (255,),
        spacing=max(2, font_size // 5),
        stroke_width=max(1, font_size // 18),
        stroke_fill=(0, 0, 0, 210),
    )
    buffer = BytesIO()
    overlay.save(buffer, format="PNG")
    return buffer.getvalue(), position


def export_timeline_video(
    clips,
    transition="Cut",
    transition_duration=0.5,
    auto_adjust=False,
    brightness=0,
    contrast=1.0,
    saturation=1.0,
    target_resolution="Original",
    text_overlay="",
    text_color="#FFFFFF",
    text_size_percent=6,
    text_position="Bottom",
):
    if not isinstance(clips, (list, tuple)) or not clips:
        raise ValueError("Upload at least one video clip.")
    if len(clips) > MAX_TIMELINE_CLIPS:
        raise ValueError(f"Use no more than {MAX_TIMELINE_CLIPS} clips per timeline.")
    if transition not in {"Cut", "Crossfade", "Wipe left", "Slide left"}:
        raise ValueError("Choose a supported clip transition.")
    if not np.isfinite(transition_duration) or not 0.1 <= transition_duration <= 1.5:
        raise ValueError("Transition duration must be between 0.1 and 1.5 seconds.")
    if not np.isfinite(text_size_percent) or not 3 <= text_size_percent <= 12:
        raise ValueError("Video text size must be between 3% and 12%.")

    source_files = {}
    for clip in clips:
        if not isinstance(clip, dict) or not isinstance(clip.get("data"), bytes):
            raise ValueError("Timeline clips must contain validated video data.")
        source_files[id(clip["data"])] = clip["data"]
    source_bytes = sum(len(data) for data in source_files.values())
    if source_bytes > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError(f"Combined clips exceed the {MAX_UPLOAD_SIZE_MB} MB upload limit.")

    ffmpeg = _get_ffmpeg_executable()
    temp_paths = []
    try:
        metadata = []
        trim_ranges = []
        playback_speeds = []
        for clip in clips:
            data = clip.get("data")
            suffix = clip.get("suffix", ".mp4")
            start = float(clip.get("trim_start", 0))
            end = float(clip.get("trim_end", 0))
            speed = float(clip.get("speed", 1))
            info = probe_video_bytes(data, suffix)
            if (
                not np.isfinite(start)
                or not np.isfinite(end)
                or start < 0
                or end <= start
                or end > info["duration"] + 1 / info["fps"]
            ):
                raise ValueError("Choose valid in and out points for every clip.")
            if not np.isfinite(speed) or not 0.5 <= speed <= 2.0:
                raise ValueError("Clip speed must be between 0.5× and 2×.")
            first_frame = min(
                info["frame_count"] - 1,
                round(start * info["fps"]),
            )
            after_last_frame = min(
                info["frame_count"],
                round(end * info["fps"]),
            )
            if after_last_frame <= first_frame:
                raise ValueError("A clip trim range must include at least one frame.")
            trim_ranges.append((start, end))
            playback_speeds.append(speed)
            metadata.append((info, after_last_frame - first_frame))

        processed_durations = [
            frame_count / (info["fps"] * speed)
            for (info, frame_count), speed in zip(metadata, playback_speeds)
        ]
        if transition != "Cut" and len(clips) > 1:
            if any(transition_duration >= duration for duration in processed_durations):
                raise ValueError("Each clip must be longer than the selected transition.")
            total_duration = sum(processed_durations) - transition_duration * (len(clips) - 1)
        else:
            total_duration = sum(processed_durations)
        if total_duration <= 0 or total_duration > MAX_VIDEO_DURATION_SECONDS:
            raise ValueError("Edited timeline must be between 0 and 120 seconds.")

        output_fps = min(max(metadata[0][0]["fps"], 1.0), 60.0)
        output_width, output_height = (
            get_target_dimensions(
                metadata[0][0]["width"],
                metadata[0][0]["height"],
                target_resolution,
                even=True,
            )
            if auto_adjust
            else (
                metadata[0][0]["width"] - metadata[0][0]["width"] % 2,
                metadata[0][0]["height"] - metadata[0][0]["height"] % 2,
            )
        )
        if output_width < 2 or output_height < 2:
            raise ValueError("The selected video dimensions are too small to export.")
        if output_width * output_height > MAX_VIDEO_PIXELS:
            raise ValueError("Output exceeds the safe 12-megapixel video limit.")
        output_frames = int(np.ceil(total_duration * output_fps))
        if output_frames > MAX_VIDEO_FRAMES:
            raise ValueError("Edited timeline exceeds the safe 7,200-frame limit.")

        source_paths = []
        processed_paths = []
        audio_streams = []
        applied_adjustments = []
        for clip, (info, _), (start, end), speed in zip(
            clips,
            metadata,
            trim_ranges,
            playback_speeds,
        ):
            suffix = Path(clip.get("suffix", ".mp4")).suffix.lower()
            if suffix not in {".mp4", ".mov", ".avi"}:
                suffix = ".mp4"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as source_file:
                source_file.write(clip["data"])
                source_path = source_file.name
            temp_paths.append(source_path)
            source_paths.append(source_path)

            edited_bytes, _, _, _, _, adjustments = export_adjusted_video(
                clip["data"],
                suffix,
                brightness,
                contrast,
                saturation,
                auto_adjust=auto_adjust,
                target_resolution="Original",
                trim_start=start,
                trim_end=end,
                playback_speed=speed,
            )
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as processed_file:
                processed_file.write(edited_bytes)
                processed_path = processed_file.name
            temp_paths.append(processed_path)
            processed_paths.append(processed_path)
            audio_streams.append(_probe_audio_track(ffmpeg, source_path))
            applied_adjustments.append(adjustments)
            del edited_bytes

        silence_inputs = {}
        ffmpeg_args = []
        for source_path, processed_path in zip(source_paths, processed_paths):
            ffmpeg_args.extend(["-i", source_path, "-i", processed_path])
        next_input_index = len(clips) * 2
        for index, has_audio in enumerate(audio_streams):
            if not has_audio:
                ffmpeg_args.extend(
                    [
                        "-f",
                        "lavfi",
                        "-t",
                        f"{processed_durations[index]:.6f}",
                        "-i",
                        "anullsrc=channel_layout=stereo:sample_rate=48000",
                    ]
                )
                silence_inputs[index] = next_input_index
                next_input_index += 1

        overlay_index = None
        if text_overlay.strip():
            overlay_data, text_position = _render_video_text_overlay(
                text_overlay,
                text_color,
                text_size_percent,
                output_width,
                output_height,
                text_position,
            )
            with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as overlay_file:
                overlay_file.write(overlay_data)
                overlay_path = overlay_file.name
            temp_paths.append(overlay_path)
            overlay_index = next_input_index
            ffmpeg_args.extend(
                [
                    "-loop",
                    "1",
                    "-framerate",
                    f"{output_fps:.6f}",
                    "-i",
                    overlay_path,
                ]
            )

        filters = []
        for index, ((info, frame_count), (start, end), speed, duration) in enumerate(
            zip(metadata, trim_ranges, playback_speeds, processed_durations)
        ):
            source_index = index * 2
            processed_index = source_index + 1
            filters.append(
                f"[{processed_index}:v:0]setpts=PTS-STARTPTS,"
                f"fps={output_fps:.6f},"
                f"scale={output_width}:{output_height}:force_original_aspect_ratio=decrease,"
                f"pad={output_width}:{output_height}:(ow-iw)/2:(oh-ih)/2,"
                f"setsar=1,format=yuv420p,settb=AVTB[v{index}]"
            )
            if audio_streams[index]:
                filters.append(
                    f"[{source_index}:a:0]atrim=start={start:.6f}:end={end:.6f},"
                    f"asetpts=PTS-STARTPTS,atempo={speed:.6f},aresample=48000,"
                    f"apad,atrim=duration={duration:.6f}[a{index}]"
                )
            else:
                filters.append(
                    f"[{silence_inputs[index]}:a:0]atrim=duration={duration:.6f},"
                    f"asetpts=PTS-STARTPTS,aresample=48000[a{index}]"
                )

        current_video = "v0"
        current_audio = "a0"
        timeline_duration = processed_durations[0]
        transition_filter = {
            "Crossfade": "fade",
            "Wipe left": "wipeleft",
            "Slide left": "slideleft",
        }.get(transition)
        for index in range(1, len(clips)):
            video_label = f"vx{index}"
            audio_label = f"ax{index}"
            if transition_filter:
                offset = timeline_duration - transition_duration
                filters.append(
                    f"[{current_video}][v{index}]xfade=transition={transition_filter}:"
                    f"duration={transition_duration:.6f}:offset={offset:.6f}[{video_label}]"
                )
                filters.append(
                    f"[{current_audio}][a{index}]acrossfade=d={transition_duration:.6f}:"
                    f"c1=tri:c2=tri[{audio_label}]"
                )
                timeline_duration += processed_durations[index] - transition_duration
            else:
                filters.append(
                    f"[{current_video}][{current_audio}][v{index}][a{index}]"
                    f"concat=n=2:v=1:a=1[{video_label}][{audio_label}]"
                )
                timeline_duration += processed_durations[index]
            current_video = video_label
            current_audio = audio_label

        if overlay_index is not None:
            overlay_margin = max(0, min(40, output_height // 20))
            overlay_y = {
                "Top": str(overlay_margin),
                "Center": "(main_h-overlay_h)/2",
                "Bottom": f"main_h-overlay_h-{overlay_margin}",
            }[text_position]
            filters.append(
                f"[{current_video}][{overlay_index}:v:0]"
                f"overlay=(main_w-overlay_w)/2:{overlay_y}:shortest=1:format=auto[vout]"
            )
            video_output_label = "vout"
        else:
            video_output_label = current_video
        audio_output_label = current_audio

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as output_file:
            output_path = output_file.name
        temp_paths.append(output_path)
        ffmpeg_args.extend(
            [
                "-filter_complex",
                ";".join(filters),
                "-map",
                f"[{video_output_label}]",
                "-map",
                f"[{audio_output_label}]",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-movflags",
                "+faststart",
                "-t",
                f"{total_duration:.6f}",
                output_path,
            ]
        )
        _run_ffmpeg(ffmpeg, ffmpeg_args)
        if os.path.getsize(output_path) > MAX_VIDEO_OUTPUT_BYTES:
            raise ValueError("Edited timeline exceeds the 200 MB export limit.")
        with open(output_path, "rb") as output_file:
            return (
                output_file.read(),
                output_frames,
                output_fps,
                output_width,
                output_height,
                total_duration,
                applied_adjustments,
            )
    finally:
        for temp_path in temp_paths:
            if os.path.exists(temp_path):
                os.remove(temp_path)



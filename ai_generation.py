import base64
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from io import BytesIO

from google import genai
from PIL import Image, UnidentifiedImageError

from authentication import ACCOUNT_DB, get_secret
from media_processing import MAX_IMAGE_PIXELS, load_uploaded_image

IMAGE_MODEL = "gemini-3.1-flash-lite-image"
VIDEO_MODEL = "gemini-omni-1.2-flash"
MAX_PROMPT_CHARS = 2000
MAX_REFERENCE_IMAGE_BYTES = 10 * 1024 * 1024
MAX_GENERATED_IMAGE_BYTES = 20 * 1024 * 1024
MAX_GENERATED_VIDEO_BYTES = 50 * 1024 * 1024
VIDEO_DURATIONS = (3, 5, 8, 10, 15)
VIDEO_RESOLUTIONS = ("360p", "720p", "1080p", "4k")


def _secret_enabled(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def generation_is_enabled():
    return _secret_enabled(get_secret("AI_GENERATION_ENABLED", False))


def generation_budget_is_approved():
    return _secret_enabled(get_secret("AI_GENERATION_BUDGET_APPROVED", False))


def generation_daily_limit():
    value = get_secret("AI_GENERATION_MAX_DAILY_REQUESTS", 0)
    if isinstance(value, bool):
        raise RuntimeError(
            "AI_GENERATION_MAX_DAILY_REQUESTS must be a nonnegative integer."
        )
    try:
        limit = int(value)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(
            "AI_GENERATION_MAX_DAILY_REQUESTS must be a nonnegative integer."
        ) from exc
    if limit < 0:
        raise RuntimeError(
            "AI_GENERATION_MAX_DAILY_REQUESTS must be a nonnegative integer."
        )
    return limit


def generation_has_api_key():
    key = get_secret("GEMINI_API_KEY")
    normalized_key = str(key or "").strip()
    return bool(normalized_key and not normalized_key.startswith("REPLACE_WITH"))


def _configured_client(api_version=None):
    if not generation_is_enabled():
        raise RuntimeError(
            "AI generation is disabled. Configure your provider budget before enabling it."
        )
    if not generation_budget_is_approved():
        raise RuntimeError(
            "Approve a provider spending limit in Streamlit secrets before generating media."
        )
    if generation_daily_limit() < 1:
        raise RuntimeError(
            "Set AI_GENERATION_MAX_DAILY_REQUESTS to a positive limit before generating media."
        )
    api_key = get_secret("GEMINI_API_KEY")
    normalized_key = str(api_key or "").strip()
    if not normalized_key or normalized_key.startswith("REPLACE_WITH"):
        raise RuntimeError("Add GEMINI_API_KEY to Streamlit secrets before generating media.")
    if api_version is None:
        return genai.Client(api_key=normalized_key)
    return genai.Client(
        api_key=normalized_key,
        http_options={"api_version": api_version},
    )


def reserve_generation_request():
    if not generation_is_enabled():
        raise RuntimeError("AI generation is disabled in Streamlit secrets.")
    if not generation_budget_is_approved():
        raise RuntimeError("Approve the provider spending limit before generating media.")
    if not generation_has_api_key():
        raise RuntimeError("Add GEMINI_API_KEY to Streamlit secrets before generating media.")
    limit = generation_daily_limit()
    if limit < 1:
        raise RuntimeError(
            "Set AI_GENERATION_MAX_DAILY_REQUESTS to a positive limit before generating media."
        )
    usage_day = datetime.now(timezone.utc).date().isoformat()
    with closing(sqlite3.connect(ACCOUNT_DB, timeout=10)) as connection:
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_generation_usage (
                    usage_day TEXT PRIMARY KEY,
                    request_count INTEGER NOT NULL CHECK (request_count >= 0)
                )
                """
            )
            row = connection.execute(
                "SELECT request_count FROM ai_generation_usage WHERE usage_day = ?",
                (usage_day,),
            ).fetchone()
            if row is None:
                request_count = 1
                connection.execute(
                    "INSERT INTO ai_generation_usage (usage_day, request_count) VALUES (?, ?)",
                    (usage_day, request_count),
                )
            else:
                request_count = int(row[0])
                if request_count >= limit:
                    raise RuntimeError(
                        "The app's configured daily generation request limit has been reached."
                    )
                request_count += 1
                connection.execute(
                    "UPDATE ai_generation_usage SET request_count = ? WHERE usage_day = ?",
                    (request_count, usage_day),
                )
    return request_count, limit


def _validated_prompt(prompt):
    prompt = str(prompt or "").strip()
    if not prompt:
        raise ValueError("Describe the image or video you want to create.")
    if len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError(f"Prompt must be {MAX_PROMPT_CHARS} characters or fewer.")
    return prompt


def prepare_reference_image(uploaded_file):
    if uploaded_file is None:
        raise ValueError("Upload a JPG or PNG photo to animate.")
    if uploaded_file.size > MAX_REFERENCE_IMAGE_BYTES:
        raise ValueError("Reference photo must be 10 MB or smaller.")

    uploaded_file.seek(0)
    image = load_uploaded_image(uploaded_file)
    image.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    output = BytesIO()
    image.save(output, format="JPEG", quality=88, optimize=True)
    image_bytes = output.getvalue()
    if len(image_bytes) > MAX_REFERENCE_IMAGE_BYTES:
        raise ValueError("The prepared reference photo exceeds the 10 MB limit.")
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return encoded, "image/jpeg"


def _decode_image_output(data):
    if not data:
        raise RuntimeError("Gemini returned no image data.")
    try:
        image_bytes = base64.b64decode(data, validate=True)
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Gemini returned an invalid image payload.") from exc
    if len(image_bytes) > MAX_GENERATED_IMAGE_BYTES:
        raise RuntimeError("The generated image exceeds the 20 MB output limit.")

    try:
        with Image.open(BytesIO(image_bytes)) as image:
            if image.format not in {"PNG", "JPEG", "WEBP"}:
                raise RuntimeError("Gemini returned an unsupported image format.")
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise RuntimeError("The generated image exceeds the safe pixel limit.")
            image.load()
            normalized = BytesIO()
            image.convert("RGBA" if "A" in image.getbands() else "RGB").save(
                normalized,
                format="PNG",
                optimize=True,
            )
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise RuntimeError("Gemini returned an unreadable image.") from exc
    normalized_bytes = normalized.getvalue()
    if len(normalized_bytes) > MAX_GENERATED_IMAGE_BYTES:
        raise RuntimeError("The generated PNG exceeds the 20 MB output limit.")
    return normalized_bytes


def generate_image(prompt):
    prompt = _validated_prompt(prompt)
    client = _configured_client()
    try:
        reserve_generation_request()
        interaction = client.interactions.create(
            model=IMAGE_MODEL,
            input=prompt,
            store=False,
            timeout=180,
        )
        image = getattr(interaction, "output_image", None)
        return _decode_image_output(getattr(image, "data", None))
    finally:
        client.close()


def generate_video(prompt, reference_image=None, duration=3, resolution="360p"):
    prompt = _validated_prompt(prompt)
    if duration not in VIDEO_DURATIONS:
        raise ValueError("Choose a supported video duration.")
    if resolution not in VIDEO_RESOLUTIONS:
        raise ValueError("Choose a supported video resolution.")

    video_input = prompt
    if reference_image is not None:
        image_data, mime_type = reference_image
        if not image_data or mime_type not in {"image/jpeg", "image/png"}:
            raise ValueError("Reference photo must be a validated JPEG or PNG image.")
        video_input = [
            {"type": "image", "data": image_data, "mime_type": mime_type},
            {"type": "text", "text": prompt},
        ]

    client = _configured_client(api_version="v1beta")
    try:
        reserve_generation_request()
        interaction = client.interactions.create(
            model=VIDEO_MODEL,
            input=video_input,
            response_format={
                "type": "video",
                "duration": f"{duration}s",
                "resolution": resolution,
            },
            store=False,
            timeout=300,
        )
        video = getattr(interaction, "output_video", None)
        data = getattr(video, "data", None)
        if not data:
            raise RuntimeError("Gemini returned no video data.")
        try:
            video_bytes = base64.b64decode(data, validate=True)
        except (ValueError, TypeError) as exc:
            raise RuntimeError("Gemini returned an invalid video payload.") from exc
        if len(video_bytes) > MAX_GENERATED_VIDEO_BYTES:
            raise RuntimeError("The generated video exceeds the 50 MB output limit.")
        if len(video_bytes) < 12 or video_bytes[4:8] != b"ftyp":
            raise RuntimeError("Gemini returned a video that is not a valid MP4 file.")
        return video_bytes
    finally:
        client.close()

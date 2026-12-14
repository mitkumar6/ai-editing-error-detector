# AI Editing Error Detector

A Streamlit media workspace for reviewing photo and sampled video-frame quality issues, editing media, and optionally generating images and short videos with Gemini.

## Project links

- Live MVP: https://ai-editing-error-detector.streamlit.app/
- Source repository: https://github.com/mitkumar6/ai-editing-error-detector

## Problem statement

Photographs and videos can contain exposure, contrast, sharpness, clipping, color balance, and noise issues that are difficult to review consistently. This project provides a simple visual inspection dashboard that reports explainable measurements for uploaded media.

## Solution

The application accepts image and video uploads, performs local computer-vision analysis, presents results in a dashboard, and exports measurement reports as CSV files. Separate workspaces provide manual/heuristic editing and optional Gemini-powered image and short-video creation.

## Features

- Streamlit login and registration with SQLite-backed accounts, Argon2id password hashes, and rate-limited sign-in/reset flows
- Dashboard with photo/video analysis and a separate Professional Editing workspace
- Photo editor with brightness, contrast, saturation, crop/rotate, filters, text, stickers, and PNG export
- Video timeline editor with up to five trimmed/speed-adjusted clips, transitions, text overlays, preserved source audio, and MP4 export
- Auto Edit mode suggests rule-based color adjustments; Manual Edit mode exposes the adjustment sliders
- Auto Edit applies a subtle Sony-inspired Camera Pro contrast finish and sharpening; it is not an official Sony profile
- Manual Edit preserves source dimensions; Auto Edit can resize photos/videos to 3K or 4K while preserving aspect ratio
- Mild Auto Edit sharpening; resizing is interpolation and does not restore missing image detail
- Photo support for JPG, JPEG, and PNG uploads
- Photo metrics for brightness, contrast, sharpness, clipping, edge density, noise, RGB balance, and a heuristic quality indicator
- RGB intensity histogram visualization
- Rule-triggered findings and recommended inspection actions
- Video support for MP4, MOV, and AVI uploads
- Even sampling of up to 10 frames from a video
- Frame-level brightness, contrast, sharpness, and issue reporting
- Advanced sampled-frame metrics for clipping, edge detail, noise, color cast, motion, flicker, and quality range
- Overall average quality, brightness, contrast, sharpness, motion, and temporal consistency indicators
- CSV download for photo and video reports
- AI Creation Studio is currently marked Coming Soon; Gemini generation cannot be started from the app UI
- AI generation is disabled unless an API key, an approved provider spending limit, explicit enable flags, and a positive daily request cap are configured
- Prompts and reference photos are sent to Google; the UI requires user consent and warns against uploading sensitive media

## Technology stack

- Python
- Streamlit
- Google GenAI SDK (`google-genai`) for optional media generation
- OpenCV
- imageio-ffmpeg (bundled FFmpeg runtime for timeline audio and transitions)
- NumPy
- Pillow
- pandas
- argon2-cffi for Argon2id password hashing

## Code structure

- `app.py` is the Streamlit entry point and contains the workspace navigation and page UI.
- `authentication.py` contains account storage, password hashing, OTP flows, and authentication screens.
- `media_processing.py` contains upload validation, image/video analysis, editing helpers, and FFmpeg-backed timeline export.
- `dashboard_page.py`, `analysis_pages.py`, `editing_pages.py`, and `ai_creation_page.py` hold the respective page layouts.
- `ai_generation.py` contains the Gemini API client calls and generated-media validation.
- `ui_components.py` contains shared styling and hero components.

## System workflow

1. The user signs in, registers, or requests a password reset through the authentication screens.
2. The user chooses photo/video analysis, professional editing, or the AI Creation Studio.
3. Media is uploaded through Streamlit's file uploader.
4. Pillow or OpenCV converts the media into a format suitable for analysis.
5. Shared analysis helpers calculate brightness, contrast, sharpness, and additional photo measurements.
6. The application displays metrics, charts, findings, and recommendations.
7. The user downloads a CSV report when required.

The Gemini generation implementation remains in the codebase, but the AI Creation page currently shows a Coming Soon notice and does not expose generation controls. If the feature is restored, prompts and validated reference images must only be sent after the owner enables generation in Streamlit secrets and the user accepts the disclosure.

The separate Professional Editing workspace provides photo and video editors with Auto Edit and Manual Edit modes. Photo edits include crop/rotate, color filters, text, and vector stickers. Video editing supports a five-segment timeline with selectable clip order, per-clip trim/split and speed changes, cut/crossfade/wipe/slide transitions, text overlays, and preservation of source audio when present. Clips without audio receive silence so timeline transitions remain aligned. Auto Edit uses explainable brightness, contrast, and saturation estimates, a subtle Sony-inspired Camera Pro contrast finish, mild sharpening, and an optional 3K/4K output target. This is a visual preset, not an official Sony camera profile or AI restoration. Photo Manual Edit preserves the post-crop dimensions. Video Manual Edit uses the first clip's dimensions (with a one-pixel adjustment if needed for MP4 encoding), scaling and padding other clips to fit. Auto resizing preserves aspect ratio but uses interpolation, not AI super-resolution, and cannot restore detail lost to blur. Video processing can require substantial time and memory.

## Photo analysis

`analyze_photo_advanced()` measures:

- Mean grayscale brightness
- Standard-deviation contrast
- Laplacian variance sharpness
- Near-black and near-white pixel percentages
- Canny edge density
- High-frequency noise estimate
- RGB channel means and color cast
- A heuristic quality indicator from 0 to 100

## Video analysis

The video view stores the upload temporarily, creates a `cv2.VideoCapture`, calculates evenly spaced frame indices, and analyzes up to 10 frames. The capture is released and the temporary file is removed after processing.

Frame measurements reuse `analyze_image()`, which reports brightness, contrast, sharpness, and simple threshold-based warnings.

## Run locally

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

Other environments can install dependencies and run:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Deployment

The live MVP is deployed on Streamlit Community Cloud using `app.py` as the main file and `requirements.txt` for dependencies.

There is no built-in username or default password. New accounts are stored in a local SQLite database. Passwords are hashed with Argon2id; existing SHA-256 password hashes are upgraded after a successful login. Sign-in attempts are rate-limited, new passwords require at least 12 characters, password-reset responses do not confirm whether an account exists, and reset codes expire after 10 minutes.

For deployment, configure Streamlit secrets. To create a bootstrap account and disable public registration, set:

```toml
ALLOW_REGISTRATION = false
ADMIN_USERNAME = "your-admin-name"
ADMIN_EMAIL = "your-admin-email@example.com"
ADMIN_PASSWORD = "REPLACE_WITH_A_RANDOM_16_PLUS_CHARACTER_SECRET"
OTP_PEPPER = "REPLACE_WITH_A_RANDOM_SECRET_AT_LEAST_32_CHARACTERS"
```

Generate a unique OTP pepper locally (for example, with Python's `secrets.token_urlsafe(32)`) and store it only in the deployment's secret manager. Do not copy real credentials into this example or commit them. Without all three admin settings (`ADMIN_USERNAME`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD`), no administrator account is created; registration remains enabled unless `ALLOW_REGISTRATION` is set to `false`. Only disable registration after the bootstrap account is configured, or nobody will be able to sign in.

The AI Creation page currently shows Coming Soon, so generation cannot be started from the app UI. The underlying Gemini integration is disabled by default. If the feature is restored, configure a Gemini API key only after reviewing the provider's current pricing and setting an external billing/usage limit. Gemini Omni video generation is paid-tier only and currently requires the `v1beta` Interactions API. Enabling generation also requires `AI_GENERATION_ENABLED = true`, `AI_GENERATION_BUDGET_APPROVED = true`, and a positive `AI_GENERATION_MAX_DAILY_REQUESTS` in Streamlit secrets. The SQLite-backed global daily request cap is a per-instance safeguard, not a dollar cap or a substitute for provider billing controls.

The Interactions API requests use `store=false` where supported, but this does not change Google account-tier data-use terms. Google's current AI Studio documentation says free-tier content may be used to improve Google products; avoid confidential or sensitive media and review the current provider terms before enabling the feature.

The authentication is hardened for a capstone/demo, not a production identity system. SQLite and the account/rate-limit data are local to one app instance and may not be durable or shared across multiple replicas. For a public production service, use a managed identity provider, a managed database, server-side rate limiting, operational monitoring, and a deployment security review. No application can be guaranteed "unhackable."

### Email OTP configuration

Forgot Password sends a six-digit OTP to the registered email address. Configure an SMTP account in Streamlit secrets:

```toml
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
SMTP_USERNAME = "your-email@gmail.com"
SMTP_PASSWORD = "your-gmail-app-password"
SMTP_FROM = "your-email@gmail.com"
```

For Gmail, enable two-step verification and create an App Password. Never commit the real password or secrets file.

`ADMIN_EMAIL` can be set on its own for password-reset delivery; it only bootstraps an account when `ADMIN_USERNAME` and `ADMIN_PASSWORD` are also configured. Rotate any mail credentials that may have been exposed previously.

If the deployment host blocks SMTP, configure Resend:

```toml
RESEND_API_KEY = "re_your_api_key"
EMAIL_FROM = "AI Editing Error Detector <onboarding@resend.dev>"
```

The Resend onboarding sender can send to the account owner's verified email. For unrestricted recipients, verify a domain in Resend.

## Supported media

- Photos: JPG, JPEG, PNG
- Videos: MP4, MOV, AVI
- Maximum video samples: 10 frames
- Maximum upload size: 200 MB per file (deployment hosts may impose a lower limit)
- Images: up to 60 megapixels
- Video processing: up to 120 seconds, 7,200 frames, and 12 megapixels per frame
- Video timeline: up to five clips/segments and 200 MB combined source media
- Edited video export: 200 MB maximum
- Edited photos: PNG export; Manual Edit keeps post-crop dimensions, Auto Edit can target 3K/4K
- Edited videos: MP4 export; Manual Edit uses the first clip's dimensions, Auto Edit can target 3K/4K; source audio is preserved when present

## Important limitation

The results are explainable, heuristic/rule-based image measurements. They are not definitive AI judgments, and they do not prove that media was edited or manipulated.

The current implementation does not analyze audio, transitions, object consistency, metadata manipulation, or all possible editing errors.

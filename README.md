# AI Editing Error Detector

A rule-based Streamlit application for reviewing common photo and sampled video-frame quality issues.

## Project links

- Live MVP: https://ai-editing-error-detector.streamlit.app/
- Source repository: https://github.com/mitkumar6/ai-editing-error-detector

## Problem statement

Photographs and videos can contain exposure, contrast, sharpness, clipping, color balance, and noise issues that are difficult to review consistently. This project provides a simple visual inspection dashboard that reports explainable measurements for uploaded media.

## Solution

The application accepts image and video uploads, performs local computer-vision analysis, presents results in a dashboard, and exports measurement reports as CSV files.

## Features

- Demo login, registration, and password reset with session-based accounts
- Dashboard for selecting photo or video analysis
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

## Technology stack

- Python
- Streamlit
- OpenCV
- NumPy
- Pillow
- pandas

## System workflow

1. The user signs in, registers, or resets a demo password through the authentication screens.
2. The user selects photo or video analysis.
3. Media is uploaded through Streamlit's file uploader.
4. Pillow or OpenCV converts the media into a format suitable for analysis.
5. Shared analysis helpers calculate brightness, contrast, sharpness, and additional photo measurements.
6. The application displays metrics, charts, findings, and recommendations.
7. The user downloads a CSV report when required.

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

Demo credentials:

- Username: `admin`
- Password: `admin123`

Registration and password resets are stored only in the current Streamlit session. They are not persistent accounts and should not be treated as production authentication.

### Email OTP configuration

Forgot Password sends a six-digit OTP to the registered email address. Configure an SMTP account in Streamlit secrets:

```toml
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
SMTP_USERNAME = "your-email@gmail.com"
SMTP_PASSWORD = "your-gmail-app-password"
SMTP_FROM = "your-email@gmail.com"
ADMIN_EMAIL = "your-email@gmail.com"
```

For Gmail, enable two-step verification and create an App Password. Never commit the real password or secrets file.

The demo accounts are stored in a local SQLite database for this app instance. This is suitable for a demo but not production authentication or durable multi-instance storage.

If the deployment host blocks SMTP, configure Resend:

```toml
RESEND_API_KEY = "re_your_api_key"
EMAIL_FROM = "AI Editing Error Detector <onboarding@resend.dev>"
ADMIN_EMAIL = "your-email@gmail.com"
```

The Resend onboarding sender can send to the account owner's verified email. For unrestricted recipients, verify a domain in Resend.

## Supported media

- Photos: JPG, JPEG, PNG
- Videos: MP4, MOV, AVI
- Maximum video samples: 10 frames

## Important limitation

The results are explainable, heuristic/rule-based image measurements. They are not definitive AI judgments, and they do not prove that media was edited or manipulated.

The current implementation does not analyze audio, transitions, object consistency, metadata manipulation, or all possible editing errors.

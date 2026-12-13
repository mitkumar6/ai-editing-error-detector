# 5-Minute Demo Script

## Setup before recording

- Open https://ai-editing-error-detector.streamlit.app/
- Keep the browser window large and clear.
- Prepare one JPG or PNG photo.
- Prepare one MP4, MOV, or AVI video.
- Close unrelated tabs and notifications.
- Mention that the app uses demo authentication and rule-based measurements.

## 0:00-0:30 - Introduction

"Hello, my name is Mit. This is my capstone project, AI Editing Error Detector. It is a Streamlit application that helps users quickly review possible photo and video quality issues.

The app uses computer-vision measurements for brightness, contrast, sharpness, clipping, color balance, edge detail, and noise. It provides explainable indicators rather than claiming definitive AI detection."

## 0:30-1:00 - Login and dashboard

Log in using the demo credentials:

- Username: `admin`
- Password: `admin123`

"The login screen is demo-only and is used only to demonstrate session navigation. After signing in, the dashboard provides separate photo and video analysis modules."

Show the dashboard cards and the project capability metrics.

## 1:00-2:00 - Photo analysis

Open Photo Analysis and upload a clear JPG or PNG image.

"Here, I upload a photo and use the Advanced Photo Analysis feature. The app calculates brightness, contrast, and Laplacian variance for sharpness.

It also estimates near-black and near-white pixels for possible clipping, measures Canny edge density, estimates high-frequency noise, and compares RGB channel averages for possible color casts."

Run the analysis.

"The report displays the quality indicator and detailed metrics. The findings are warnings triggered by transparent thresholds. The quality indicator is a heuristic score, not an AI confidence score."

Show the histogram and findings.

## 2:00-2:30 - Photo export

Click Download Photo Report.

"The detailed results can be exported as a CSV file for review or further validation."

## 2:30-4:00 - Video analysis

Open Video Analysis and upload a supported MP4, MOV, or AVI file.

"For video, the application reads the file temporarily, determines the total frames and FPS, and evenly samples up to 10 frames. Each frame is measured using the advanced photo diagnostics for brightness, contrast, sharpness, clipping, edge detail, noise, and color cast.

It also compares consecutive sampled frames for motion and summarizes brightness flicker, average quality, quality range, average motion, and findings across the full sample."

Click Analyze Video.

"The overview shows total frames, FPS, and the number of frames analyzed. The report then lists each sampled frame with its measurements and triggered warnings."

Mention that the current implementation does not analyze audio or transitions.

## 4:00-4:30 - Video export

Click Download report as CSV.

"The frame-level report can be exported as CSV. This makes the measurements easy to share and compare."

## 4:30-5:00 - Closing

"In summary, AI Editing Error Detector is a practical dashboard for reviewing photo and sampled video-frame quality. It combines OpenCV, NumPy, Pillow, pandas, and Streamlit in a live, accessible MVP.

The key limitation is that the findings are heuristic indicators, not definitive proof of editing errors or manipulation. Future improvements can add larger test datasets, validated thresholds, transition detection, and audio analysis."

End with:

- Live MVP link
- GitHub repository link
- Application name

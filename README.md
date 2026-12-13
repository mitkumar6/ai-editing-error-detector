# AI Editing Error Detector

A Streamlit application for reviewing common photo and sampled video-frame quality issues.

## Features

- Demo login screen
- Photo analysis for brightness, contrast, sharpness, clipping, color cast, edge detail, and noise
- Video analysis using up to 10 evenly sampled frames
- CSV export for photo and video reports

## Run locally

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

## Deployment

Deploy `app.py` to Streamlit Community Cloud using this repository and `requirements.txt`.

Demo credentials:

- Username: `admin`
- Password: `admin123`

## Important limitation

The results are explainable, heuristic/rule-based image measurements. They are not definitive AI judgments or proof that media was edited or manipulated.

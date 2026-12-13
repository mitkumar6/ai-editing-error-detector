# Project instructions

## Project overview

- This is a single-file Streamlit application in `app.py`.
- The app provides a login screen, photo quality analysis, and sampled video-frame analysis.
- Image measurements use OpenCV and NumPy. Uploaded photos use Pillow, results use Streamlit, and CSV reports use pandas.
- Treat findings as heuristic/rule-based measurements, not definitive AI judgments.

## Working in this repository

- Keep implementation in `app.py` unless extraction clearly improves maintainability.
- Use the existing `.venv` on Windows: prefer `.venv\Scripts\python.exe` and `.venv\Scripts\streamlit.exe`.
- There is no dependency manifest or automated test suite. Do not claim that a package build or test command exists.

## Run and validate

- Launch with:

  ```powershell
  .\.venv\Scripts\streamlit.exe run app.py
  ```

- After Python changes, run:

  ```powershell
  .\.venv\Scripts\python.exe -m py_compile app.py
  ```

- Exercise the affected Streamlit view, including photo or video upload and report export when relevant.

## Code conventions

- Preserve shared helpers `analyze_image()` and `analyze_photo_advanced()` rather than duplicating OpenCV calculations.
- Preserve session navigation through `st.session_state["nav"]`.
- Keep threshold calculations in the existing analysis helpers.
- Release `cv2.VideoCapture` instances and remove temporary video files in `finally`.
- Keep CSS within valid triple-quoted `st.markdown(..., unsafe_allow_html=True)` strings.
- Preserve supported uploads: photos as JPG/JPEG/PNG and videos as MP4/MOV/AVI, up to 10 sampled frames.

## Security and reliability

- The login is demo-only; do not present it as production authentication.
- Do not log passwords or uploaded media.
- Treat uploaded files as untrusted and display clear Streamlit errors.
- Make surgical edits and report syntax or runtime failures explicitly.

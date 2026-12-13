from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "AI_Editing_Error_Detector_Project_Documentation.pdf"
SCREENSHOT = ROOT / "dashboard_screenshot.png"


styles = getSampleStyleSheet()
styles.add(ParagraphStyle(
    name="CoverTitle",
    parent=styles["Title"],
    fontSize=24,
    leading=30,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#16324F"),
    spaceAfter=18,
))
styles.add(ParagraphStyle(
    name="CoverSubtitle",
    parent=styles["Heading2"],
    fontSize=12,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#456268"),
    spaceAfter=8,
))


def heading(text):
    return Paragraph(text, styles["Heading2"])


def paragraph(text):
    return Paragraph(text, styles["BodyText"])


def bullet(text):
    return Paragraph(f"• {text}", styles["BodyText"])


doc = SimpleDocTemplate(
    str(OUTPUT),
    pagesize=A4,
    rightMargin=0.55 * inch,
    leftMargin=0.55 * inch,
    topMargin=0.55 * inch,
    bottomMargin=0.55 * inch,
    title="AI Editing Error Detector Project Documentation",
    author="Mit Bhundiya",
)

story = [
    Spacer(1, 0.8 * inch),
    Paragraph("AI Editing Error Detector", styles["CoverTitle"]),
    Paragraph("Capstone Project - Week 3 Submission", styles["CoverSubtitle"]),
    Paragraph("Project Documentation", styles["CoverSubtitle"]),
    Spacer(1, 0.35 * inch),
]

if SCREENSHOT.exists():
    story.append(Image(str(SCREENSHOT), width=6.8 * inch, height=3.75 * inch))
    story.append(Spacer(1, 0.25 * inch))

story.extend([
    Table(
        [
            ["Live MVP", "https://ai-editing-error-detector.streamlit.app/"],
            ["GitHub Repository", "https://github.com/mitkumar6/ai-editing-error-detector"],
            ["Demo Username", "admin"],
            ["Demo Password", "admin123"],
        ],
        colWidths=[1.55 * inch, 5.25 * inch],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EDF4F7")),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#16324F")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#A9BEC4")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]),
    ),
    Spacer(1, 0.25 * inch),
    heading("1. Project Overview"),
    paragraph(
        "AI Editing Error Detector is a Streamlit application for reviewing common photo and "
        "sampled video-frame quality issues. It presents explainable computer-vision "
        "measurements in a simple dashboard and exports the results as CSV reports."
    ),
    heading("2. Problem Statement"),
    paragraph(
        "Photographs and videos can contain exposure, contrast, sharpness, clipping, color "
        "balance, and noise problems that are difficult to review consistently. Many users "
        "need a quick initial inspection before manual editing or production review."
    ),
    heading("3. Proposed Solution"),
    paragraph(
        "The application accepts supported image and video uploads, applies local OpenCV "
        "and NumPy measurements, presents metrics and findings through Streamlit, and "
        "provides downloadable reports. The implementation is designed to be transparent "
        "and does not rely on a learned model."
    ),
    heading("4. Key Features"),
])

for text in [
    "Demo login and session-based navigation",
    "JPG, JPEG, and PNG photo uploads",
    "MP4, MOV, and AVI video uploads",
    "Brightness, contrast, and Laplacian sharpness measurements",
    "Clipping, edge density, noise, RGB balance, and color-cast indicators",
    "Heuristic quality indicator on a 0-100 scale",
    "RGB intensity histogram visualization",
    "Even sampling of up to 10 video frames",
    "Frame-level result table and CSV export",
    "Advanced sampled-frame motion and temporal consistency metrics",
    "Average quality, brightness flicker, and quality-range summaries",
]:
    story.append(bullet(text))

story.extend([
    heading("5. Technology Stack"),
    Table(
        [
            ["Component", "Technology"],
            ["Application framework", "Streamlit"],
            ["Image analysis", "OpenCV, NumPy"],
            ["Photo handling", "Pillow"],
            ["Reporting", "pandas"],
            ["Language", "Python"],
            ["Deployment", "Streamlit Community Cloud"],
        ],
        colWidths=[2.1 * inch, 4.7 * inch],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16324F")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#A9BEC4")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EDF4F7")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]),
    ),
    heading("6. System Workflow"),
])

workflow = [
    "The user opens the demo login screen.",
    "The user signs in and opens the photo or video module.",
    "Pillow or OpenCV reads the uploaded media.",
    "Shared analysis helpers calculate the configured measurements.",
    "Streamlit renders metrics, charts, findings, and recommendations.",
    "The user downloads a CSV report when needed.",
]
for index, text in enumerate(workflow, start=1):
    story.append(bullet(f"{index}. {text}"))

story.extend([
    heading("7. Photo Analysis Method"),
    paragraph(
        "The advanced photo helper calculates mean grayscale brightness, standard-deviation "
        "contrast, Laplacian variance sharpness, near-black and near-white pixel percentages, "
        "Canny edge density, median absolute-deviation-based noise estimate, RGB channel means, "
        "and color-cast spread."
    ),
    paragraph(
        "The heuristic quality indicator starts from 100 and applies penalties for exposure "
        "clipping, low brightness or contrast, low sharpness, color cast, and elevated noise."
    ),
    heading("8. Video Analysis Method"),
    paragraph(
        "The video is copied to a temporary file and opened with cv2.VideoCapture. The application "
        "samples at most 10 evenly spaced frame positions, converts them to RGB, and reuses the "
        "advanced photo analysis helper. Frame data includes brightness, contrast, sharpness, "
        "clipping, edge detail, noise, color cast, quality, and motion. The report also summarizes "
        "average quality, brightness flicker, average motion, and quality range."
    ),
    heading("9. Limitations"),
])

for text in [
    "The login is demonstration authentication, not production-grade security.",
    "The output is heuristic and should not be presented as definitive AI evidence.",
    "The current version does not analyze audio.",
    "The current version does not detect transitions or every editing mistake.",
    "Object consistency, metadata manipulation, and learned forgery detection are not implemented.",
]:
    story.append(bullet(text))

story.extend([
    heading("10. Future Improvements"),
])
for text in [
    "Validate thresholds using a diverse labeled test dataset",
    "Add transition, scene-change, and audio checks",
    "Improve model-based media authenticity analysis",
    "Add user accounts and secure authentication",
    "Add historical reports and project-level dashboards",
    "Support batch image and video processing",
]:
    story.append(bullet(text))

story.extend([
    Spacer(1, 0.2 * inch),
    heading("11. Deployment and Repository"),
    paragraph(
        "The application is deployed on Streamlit Community Cloud. Source code and instructions "
        "are maintained in the public GitHub repository."
    ),
    paragraph(
        "<b>Live MVP:</b> https://ai-editing-error-detector.streamlit.app/<br/>"
        "<b>Source repository:</b> https://github.com/mitkumar6/ai-editing-error-detector"
    ),
])

doc.build(story)
print(OUTPUT)

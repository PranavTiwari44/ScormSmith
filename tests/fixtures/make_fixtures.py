"""Make the tiny test documents used by the parser tests.

Run from the project root:  uv run python tests/fixtures/make_fixtures.py

The files are committed, so this only needs to run again if you change the content here.
The tests check the exact headings and table rows written below.
"""

from pathlib import Path

from docx import Document as DocxDocument
from docx.shared import Inches
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.util import Inches as PptxInches
from pptx.util import Pt
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = Path(__file__).parent

LOAD_TABLE = [
    ["Ladder type", "Max load (kg)", "Typical use"],
    ["Type IA", "136", "Industrial"],
    ["Type I", "113", "Commercial"],
    ["Type II", "102", "Light trade"],
    ["Type III", "91", "Household"],
]


def make_pdf(path: Path) -> None:
    """Two pages, three headings, one table with numbers."""
    styles = getSampleStyleSheet()
    body = styles["BodyText"]
    story = [
        Paragraph("Ladder Safety Basics", styles["Title"]),
        Paragraph("Choosing a Ladder", styles["Heading1"]),
        Paragraph(
            "Pick a ladder that is rated for your weight plus the weight of your tools. "
            "Every ladder has a duty rating printed on its side label.",
            body,
        ),
        Spacer(1, 12),
        Paragraph("Table 1: Ladder load ratings", body),
        Table(
            LOAD_TABLE,
            style=TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ]
            ),
        ),
        PageBreak(),
        Paragraph("Setting Up the Ladder", styles["Heading1"]),
        Paragraph(
            "Place the ladder on firm, level ground. Check the feet and rungs for damage "
            "before you climb.",
            body,
        ),
        Paragraph("The 4-to-1 Rule", styles["Heading2"]),
        Paragraph(
            "For every 4 metres of height, move the base 1 metre away from the wall. "
            "This gives an angle of about 75 degrees.",
            body,
        ),
    ]
    SimpleDocTemplate(str(path), pagesize=LETTER, title="Ladder Safety Basics").build(story)


def make_image(path: Path) -> None:
    """A small diagram-like picture to embed in the DOCX."""
    img = Image.new("RGB", (240, 160), "white")
    draw = ImageDraw.Draw(img)
    draw.line((40, 150, 160, 10), fill="black", width=6)  # ladder rail
    draw.line((70, 150, 190, 10), fill="black", width=6)  # ladder rail
    draw.line((20, 150, 230, 150), fill="green", width=4)  # ground
    draw.line((200, 0, 200, 150), fill="grey", width=4)  # wall
    img.save(path)


def make_docx(path: Path, image_path: Path) -> None:
    """Three Heading 1 sections, one with an image."""
    doc = DocxDocument()
    doc.core_properties.title = "Working at Heights"
    doc.add_heading("Working at Heights", level=0)

    doc.add_heading("Know the Hazards", level=1)
    doc.add_paragraph(
        "Falls are a leading cause of serious injury at work. Most falls happen from "
        "less than 3 metres."
    )

    doc.add_heading("Use Fall Protection", level=1)
    doc.add_paragraph("Use guardrails first. If guardrails are not possible, use a harness.")
    doc.add_picture(str(image_path), width=Inches(2.5))
    doc.add_paragraph("Figure 1: A ladder leaning against a wall.")

    doc.add_heading("Inspect Your Equipment", level=1)
    doc.add_paragraph("Check harnesses and lanyards before every use. Remove damaged gear.")
    doc.save(path)


def make_pptx(path: Path) -> None:
    """Three slides, each with a title and bullet points."""
    prs = Presentation()
    layout = prs.slide_layouts[1]  # "Title and Content"
    slides = [
        (
            "Why Ladder Safety Matters",
            ["Falls cause many workplace injuries", "Most are preventable"],
        ),
        ("Three Points of Contact", ["Two hands and one foot", "Or two feet and one hand"]),
        ("Before You Climb", ["Check the rungs", "Check the feet", "Read the label"]),
    ]
    for title, bullets in slides:
        slide = prs.slides.add_slide(layout)
        slide.shapes.title.text = title
        frame = slide.placeholders[1].text_frame
        frame.text = bullets[0]
        for line in bullets[1:]:
            frame.add_paragraph().text = line
        for para in frame.paragraphs:
            para.font.size = Pt(24)
    prs.slide_width = PptxInches(10)
    prs.save(path)


def main() -> None:
    image_path = HERE / "ladder.png"
    make_image(image_path)
    make_pdf(HERE / "sample.pdf")
    make_docx(HERE / "sample.docx", image_path)
    make_pptx(HERE / "sample.pptx")
    print(f"Wrote fixtures to {HERE}")


if __name__ == "__main__":
    main()

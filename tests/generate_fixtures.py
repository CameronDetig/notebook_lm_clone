#!/usr/bin/env python3
"""
Generate binary test fixture files (sample.pdf, sample.pptx).

Run once before running tests:
    python tests/generate_fixtures.py

Requirements:
    pip install reportlab python-pptx
"""

from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"
FIXTURES_DIR.mkdir(exist_ok=True)


def generate_sample_pdf():
    """Create a 2-page PDF with known text content."""
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    pdf_path = FIXTURES_DIR / "sample.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=letter)

    # Page 1
    c.setFont("Helvetica", 14)
    c.drawString(72, 720, "Introduction to Machine Learning")
    c.setFont("Helvetica", 11)
    c.drawString(72, 690, "Machine learning is a subset of artificial intelligence")
    c.drawString(72, 675, "that focuses on building systems that learn from data.")
    c.drawString(72, 645, "Supervised learning uses labeled data to train models.")
    c.drawString(72, 630, "Common algorithms include linear regression and neural networks.")
    c.showPage()

    # Page 2
    c.setFont("Helvetica", 14)
    c.drawString(72, 720, "Advanced Topics")
    c.setFont("Helvetica", 11)
    c.drawString(72, 690, "Overfitting occurs when a model learns noise in the training data.")
    c.drawString(72, 675, "Regularization techniques help prevent overfitting.")
    c.drawString(72, 645, "Cross-validation assesses how well a model generalizes.")
    c.showPage()

    c.save()
    print(f"Created {pdf_path}")


def generate_sample_pptx():
    """Create a 2-slide PPTX with known text content."""
    from pptx import Presentation
    from pptx.util import Inches

    pptx_path = FIXTURES_DIR / "sample.pptx"
    prs = Presentation()

    # Slide 1
    slide1 = prs.slides.add_slide(prs.slide_layouts[1])  # Title + Content
    slide1.shapes.title.text = "Introduction to Machine Learning"
    slide1.placeholders[1].text = (
        "Machine learning is a subset of artificial intelligence.\n"
        "Supervised learning uses labeled data.\n"
        "Common algorithms: linear regression, decision trees, neural networks."
    )

    # Slide 2
    slide2 = prs.slides.add_slide(prs.slide_layouts[1])
    slide2.shapes.title.text = "Advanced Topics"
    slide2.placeholders[1].text = (
        "Overfitting: model learns noise in training data.\n"
        "Regularization prevents overfitting.\n"
        "Cross-validation assesses generalization."
    )

    prs.save(str(pptx_path))
    print(f"Created {pptx_path}")


if __name__ == "__main__":
    print("Generating test fixtures...")
    try:
        generate_sample_pdf()
    except ImportError:
        print("  SKIP sample.pdf — install reportlab: pip install reportlab")
    try:
        generate_sample_pptx()
    except ImportError:
        print("  SKIP sample.pptx — install python-pptx: pip install python-pptx")
    print("Done.")

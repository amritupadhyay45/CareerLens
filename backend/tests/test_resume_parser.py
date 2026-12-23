import pytest
from fpdf import FPDF

from app.services.pdf_parser import PdfExtractionError, extract_text_from_pdf
from app.services.skill_extractor import parse_resume_text


def build_pdf(text: str) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in text.splitlines():
        pdf.multi_cell(pdf.epw, 6, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


SAMPLE_RESUME_TEXT = """Jane Doe
jane.doe@example.com | +1 415 555 0132

Summary
Backend engineer with 4 years of experience building REST APIs.

Skills
Python, Express, FastAPI, PostgreSQL, Docker, React, TypeScript, Machine Learning,
scikit-learn, spaCy, Git, GitHub Actions, AWS, CI/CD

Experience
Software Engineer, Acme Corp (2021 - Present)
- Built microservices with Python and Docker
- Designed SQL schema and wrote SQLAlchemy models
"""


def test_extract_text_from_pdf_returns_content() -> None:
    pdf_bytes = build_pdf(SAMPLE_RESUME_TEXT)
    text = extract_text_from_pdf(pdf_bytes)
    assert "Jane Doe" in text
    assert "FastAPI" in text


def test_extract_text_rejects_invalid_pdf() -> None:
    with pytest.raises(PdfExtractionError):
        extract_text_from_pdf(b"this is not a pdf at all")


def test_parse_resume_text_extracts_structured_data() -> None:
    pdf_bytes = build_pdf(SAMPLE_RESUME_TEXT)
    text = extract_text_from_pdf(pdf_bytes)
    parsed = parse_resume_text(text)

    assert parsed["candidate_name"] == "Jane Doe"
    assert parsed["emails"] == ["jane.doe@example.com"]
    assert "+1 415 555 0132" in parsed["phones"]
    assert parsed["years_of_experience"] == 4
    assert "Python" in parsed["skills"]
    assert "FastAPI" in parsed["skills"]
    assert "Express" in parsed["skills"]
    assert "PostgreSQL" in parsed["skills"]
    assert "scikit-learn" in parsed["skills"]
    assert parsed["skill_count"] == len(parsed["skills"])


def test_cv_and_core_cs_skills_are_extracted() -> None:
    parsed = parse_resume_text(
        "Skills: OpenCV, MediaPipe, Matplotlib, Generative AI, Operating Systems, DBMS"
    )
    for skill in ["OpenCV", "MediaPipe", "Matplotlib", "Generative AI", "Operating Systems", "DBMS"]:
        assert skill in parsed["skills"]


def test_years_of_experience_is_none_when_not_stated() -> None:
    parsed = parse_resume_text("Development Intern, May 2026 - July 2026")
    assert parsed["years_of_experience"] is None


def test_lowercase_express_verb_is_not_a_skill() -> None:
    parsed = parse_resume_text("We express our ideas clearly in code reviews.")
    assert "Express" not in parsed["skills"]

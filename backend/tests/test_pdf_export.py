from datetime import date
from io import BytesIO

import pytest
from pypdf import PdfReader

from app.schemas.optimizer import OptimizedContent
from app.services.pdf_export import STYLES, clean, render_pdf
from app.services.resume_quality import build_quality_report
from app.services.skill_extractor import parse_resume_text


def bullet(text: str) -> dict:
    return {"text": text, "original": None, "status": "optimized", "new_terms": []}


def content(**overrides: object) -> dict:
    base = {
        "header": {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "+1 415 555 0132",
            "links": ["github.com/janedoe"],
        },
        "summary": "Backend developer who builds REST services in Python and enjoys testing "
        "systems that need to stay reliable under load for many internal users.",
        "summary_new_terms": [],
        "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Git", "React", "VS Code"],
        "experience": [
            {
                "title": "Software Engineer",
                "organization": "Acme Corp",
                "dates": "Jan 2022 - Present",
                "bullets": [
                    bullet("Built 12 REST endpoints in FastAPI serving 3 internal teams"),
                    bullet("Reduced report generation time by 40% after tuning PostgreSQL queries"),
                ],
            }
        ],
        "projects": [
            {"name": "Resume Matcher", "technologies": "Python, spaCy",
             "bullets": [bullet("Developed a skill extractor covering 90 skills")]}
        ],
        "education": [
            {"degree": "B.Tech Computer Science", "institution": "State University",
             "dates": "2018 - 2022", "details": "CGPA: 8.1"}
        ],
        "certifications": ["Oracle Cloud Foundations Associate"],
    }
    base.update(overrides)
    return OptimizedContent.model_validate(base).model_dump()


def text_of(pdf: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)


@pytest.mark.parametrize("template", list(STYLES))
def test_every_template_renders_a_real_text_pdf(template: str) -> None:
    pdf = render_pdf(content(), template)

    assert pdf.startswith(b"%PDF-")
    text = text_of(pdf)
    for expected in ("Jane Doe", "jane@example.com", "SUMMARY", "SKILLS", "EXPERIENCE",
                     "PROJECTS", "EDUCATION", "CERTIFICATIONS", "Software Engineer",
                     "Built 12 REST endpoints", "Jan 2022 - Present", "CGPA: 8.1"):
        assert expected in text, f"{expected!r} missing from {template} PDF"


def test_skills_are_grouped_by_category() -> None:
    text = text_of(render_pdf(content(), "classic"))
    assert "Languages: Python" in text
    assert "Backend: FastAPI" in text
    assert "Other: VS Code" in text


def test_empty_sections_are_omitted() -> None:
    pdf = render_pdf(content(projects=[], certifications=[], summary=""), "modern")
    text = text_of(pdf)
    assert "PROJECTS" not in text and "CERTIFICATIONS" not in text and "SUMMARY" not in text
    assert "EXPERIENCE" in text


def test_smart_punctuation_is_kept_readable_and_unsupported_characters_are_replaced() -> None:
    assert clean("May 2026 \u2013 July 2026 \u201cquoted\u201d it\u2019s \u2022") == (
        'May 2026 - July 2026 "quoted" it\'s -'
    )
    assert clean("\u0928\u092e\u0938\u094d\u0924\u0947") == "??????"
    assert clean(None) == ""

    pdf = render_pdf(
        content(header={"name": "Jos\u00e9 \u0928", "email": None, "phone": None, "links": []}),
        "classic",
    )
    assert "Jos\u00e9 ?" in text_of(pdf)


def test_long_resumes_flow_onto_more_pages_without_losing_text() -> None:
    many = [bullet(f"Delivered feature number {i} for the platform with careful testing") for i in range(11)]
    jobs = [
        {"title": f"Engineer {i}", "organization": f"Company {i}", "dates": f"Jan {2000 + i} - Dec {2000 + i}",
         "bullets": many}
        for i in range(8)
    ]
    pdf = render_pdf(content(experience=jobs), "professional")

    assert len(PdfReader(BytesIO(pdf)).pages) >= 2
    text = text_of(pdf)
    assert "Engineer 0" in text and "Engineer 7" in text
    assert text.count("Delivered feature number") == 88


def test_a_very_long_title_wraps_instead_of_overlapping_the_dates() -> None:
    long_title = "Senior Principal Staff Software Engineering Manager for Platform Reliability"
    jobs = [{"title": long_title, "organization": "A Company With A Very Long Legal Name Incorporated",
             "dates": "Jan 2020 - Present", "bullets": [bullet("Kept things running")]}]
    text = text_of(render_pdf(content(experience=jobs), "classic"))
    assert long_title in text.replace("\n", " ")
    assert "Jan 2020 - Present" in text


def test_the_generated_pdf_passes_through_our_own_quality_checker() -> None:
    text = text_of(render_pdf(content(), "classic"))
    report = build_quality_report(text, parse_resume_text(text), date(2026, 12, 23))
    by_key = {c["key"]: c for c in report["categories"]}

    assert by_key["contact"]["score"] == 15
    assert by_key["sections"]["score"] == 20
    assert by_key["bullets"]["findings"][0]["ok"] is True
    assert by_key["parser"]["status"] == "good"
    assert {"summary", "skills", "experience", "projects", "education", "certifications"} <= set(
        report["stats"]["sections"]
    )


def test_alternative_spellings_are_grouped_with_their_skill() -> None:
    text = text_of(render_pdf(content(skills=["React.js", "Express.js", "Node.js", "Scikit-learn", "VS Code"]), "modern"))
    assert "Frontend: React.js" in text
    assert "Backend: Express.js, Node.js" in text or "Backend: Node.js, Express.js" in text
    assert "AI & Data: Scikit-learn" in text
    assert "Other: VS Code" in text

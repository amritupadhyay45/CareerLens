import copy
from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core.config import settings
from app.services.report_pdf import build_report_pdf, score_band
from tests.test_analyses_api import BACKEND_JD, analyze, register_and_login, upload_resume

GENERATED = date(2026, 12, 23)

BREAKDOWN = {
    "overall_score": 62.4,
    "components": {
        "skill_coverage": {"value": 0.5, "weight": 0.6, "matched_count": 3, "required_count": 6},
        "semantic_similarity": {
            "raw_cosine": 0.53, "normalized": 0.66, "weight": 0.4, "floor": 0.2, "ceiling": 0.7,
        },
    },
    "matched_skills": ["Python", "Git", "React"],
    "missing_skills": ["Docker", "AWS", "Kubernetes"],
    "related_skills": [{"missing_skill": "Docker", "similar_resume_skill": "Git", "similarity": 0.61}],
    "top_matching_passages": [
        {"job_passage": "We need Python.", "resume_passage": "Built things in Python.", "similarity": 0.64},
    ],
    "weakest_passages": [],
    "notes": [],
    "insights": {
        "skill_table": [
            {"skill": "Python", "category": "Languages", "resume_count": 4, "job_count": 2, "status": "matched"},
            {"skill": "Docker", "category": "DevOps & Cloud", "resume_count": 0, "job_count": 1, "status": "missing"},
            {"skill": "Postman", "category": "Tools & Practices", "resume_count": 2, "job_count": 0, "status": "unrequired"},
        ],
        "skill_split": {"matched": 3, "missing": 3, "unrequired": 1},
        "category_coverage": [
            {"category": "Languages", "required": 2, "matched": 2, "resume_total": 4, "coverage": 1.0},
            {"category": "DevOps & Cloud", "required": 3, "matched": 0, "resume_total": 0, "coverage": 0.0},
            {"category": "Tools & Practices", "required": 0, "matched": 0, "resume_total": 2, "coverage": None},
        ],
        "keywords": {"score": 0.5, "total": 4, "matched": ["backend", "design"], "missing": ["kafka", "queue"]},
        "experience": {
            "required_years": 2, "resume_years": 0.2, "basis": "dated roles", "score": 0.1,
            "note": "Estimated from dated roles in the Experience section.",
        },
        "job_signals": {"work_policy": ["hybrid"]},
        "job_highlights": [],
    },
}

RECOMMENDATIONS = {
    "model": "gemini-test",
    "usage": {},
    "meta": {"strengths_dropped": 2},
    "content": {
        "overall_assessment": "A reasonable fit with clear infrastructure gaps.",
        "summary": "Solid backend base.",
        "strengths": [
            {"title": "REST API testing", "evidence_quote": "Validated 6 REST API endpoints in Postman",
             "why_it_matters": "The role tests services."},
        ],
        "skill_gap_explanations": [
            {"skill": "Docker", "why_it_matters": "Used for deployment.", "how_to_close_gap": "Containerise a project."},
        ],
        "resume_improvements": [
            {"section": "Projects", "suggestion": "Add outcomes.", "priority": "high"},
        ],
    },
}


def analysis(**overrides: object) -> SimpleNamespace:
    base = {
        "job_title": "Backend Intern",
        "overall_score": 62.4,
        "breakdown": copy.deepcopy(BREAKDOWN),
        "recommendations": None,
        "created_at": datetime(2026, 12, 20, 9, 30, tzinfo=timezone.utc),
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def text_of(pdf: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)


def flat(pdf: bytes) -> str:
    return " ".join(text_of(pdf).split())


def render(**overrides: object) -> bytes:
    return build_report_pdf(analysis(**overrides), "resume.pdf", GENERATED)


def test_report_contains_the_stored_numbers_and_sections() -> None:
    text = flat(render())

    for expected in (
        "CareerLens analysis report", "Backend Intern", "Resume: resume.pdf",
        "Analysed December 20, 2026", "Report generated December 23, 2026",
        "62.4", "out of 100", "Partial overlap",
        "Skills (weight 60%)", "50%", "3 of 6 skills from the job description appear in your resume",
        "Meaning (weight 40%)", "66%", "raw cosine 0.53",
        "Keywords (context)", "Experience (context)", "10%",
        "On your resume (3)", "Python, Git, React", "Missing from your resume (3)", "Docker, AWS, Kubernetes",
        "Docker is close in meaning to Git (similarity 0.61)",
        "Coverage by skill category", "Skill comparison", "Not required",
        "The job asks for 2+ years. Your resume shows 0.2 years (dated roles).",
        "Work policy mentioned: hybrid",
        "Keywords found in your resume: backend, design", "Keywords not found: kafka, queue",
        "Best-matching passages", "Built things in Python.",
        "How to read this report", "Overall score = 60% skill coverage + 40% semantic similarity",
        "This is not an ATS score",
    ):
        assert expected in text, f"{expected!r} missing"


def test_categories_with_nothing_required_are_left_out_of_the_coverage_table() -> None:
    coverage = flat(render()).split("Coverage by skill category")[1].split("Skill comparison")[0]
    assert "Languages" in coverage and "DevOps & Cloud" in coverage
    assert "Tools & Practices" not in coverage


def test_footer_numbers_every_page_with_the_real_total() -> None:
    reader = PdfReader(BytesIO(render()))
    total = len(reader.pages)
    for number, page in enumerate(reader.pages, start=1):
        assert f"Page {number} of {total}" in " ".join(page.extract_text().split())


def test_without_ai_feedback_the_report_says_so() -> None:
    text = flat(render())
    assert "AI feedback has not been generated for this analysis." in text
    assert "Strengths, with evidence" not in text


def test_ai_feedback_is_included_with_its_caveats() -> None:
    text = flat(render(recommendations=RECOMMENDATIONS))

    for expected in (
        "Overall assessment", "A reasonable fit with clear infrastructure gaps.",
        "Strengths, with evidence from your resume", "REST API testing",
        '"Validated 6 REST API endpoints in Postman"',
        "How to close it: Containerise a project.", "[high] Projects: Add outcomes.",
        "Generated by gemini-test. AI suggestions can be wrong; review them before using.",
        "2 suggested strength(s) were removed because their quote was not found in the resume.",
    ):
        assert expected in text, f"{expected!r} missing"


def test_recommendations_saved_before_strengths_existed_still_render() -> None:
    old = {"model": "old", "usage": {}, "content": {"summary": "Older summary.",
           "skill_gap_explanations": [], "resume_improvements": []}}
    text = flat(render(recommendations=old))
    assert "Older summary." in text and "Strengths, with evidence" not in text


def test_an_analysis_saved_before_insights_existed_explains_how_to_upgrade_it() -> None:
    legacy = copy.deepcopy(BREAKDOWN)
    del legacy["insights"]
    text = flat(render(breakdown=legacy))

    assert "saved before the detailed insights existed" in text
    assert "Skill comparison" not in text and "Keywords (context)" not in text
    assert "62.4" in text and "Missing from your resume (3)" in text


def test_a_job_with_no_known_skills_is_described_honestly() -> None:
    blank = copy.deepcopy(BREAKDOWN)
    blank["components"]["skill_coverage"] = {"value": None, "weight": 0.0, "matched_count": 0, "required_count": 0}
    blank["components"]["semantic_similarity"]["weight"] = 1.0
    blank["matched_skills"], blank["missing_skills"] = [], []
    blank["notes"] = ["No known skills were found in the job description, so the score uses semantic similarity only."]
    text = flat(render(breakdown=blank))

    assert "No known skills were found in the job description." in text
    assert "Skills (weight 0%) n/a" in text
    assert "None of the skills in the job description were found." in text
    assert "Nothing missing." in text
    assert "Overall score = 0% skill coverage + 100% semantic similarity" in text


@pytest.mark.parametrize(("score", "band"), [(100, "Strong overlap"), (70, "Strong overlap"), (69.9, "Partial overlap"),
                                              (45, "Partial overlap"), (44.9, "Limited overlap"), (0, "Limited overlap")])
def test_score_bands_match_the_app(score: float, band: str) -> None:
    assert score_band(score) == band


def test_large_and_awkward_inputs_flow_onto_more_pages_without_error() -> None:
    big = copy.deepcopy(BREAKDOWN)
    big["matched_skills"] = [f"Skill{i}" for i in range(120)]
    big["missing_skills"] = ["Z" * 200]
    big["insights"]["skill_table"] = [
        {"skill": f"Skill{i}", "category": "Languages", "resume_count": i, "job_count": 1, "status": "matched"}
        for i in range(60)
    ]
    big["top_matching_passages"][0]["resume_passage"] = "W" * 900
    recs = copy.deepcopy(RECOMMENDATIONS)
    recs["content"]["resume_improvements"] = [
        {"section": "S", "suggestion": "Improve this thing. " * 30, "priority": "low"} for _ in range(10)
    ]
    pdf = render(breakdown=big, recommendations=recs, job_title="T" * 250)
    reader = PdfReader(BytesIO(pdf))

    assert len(reader.pages) >= 3
    text = flat(pdf)
    assert "Skill119" in text
    assert "35 more skill(s) not shown." in text


def test_unsupported_characters_do_not_break_the_report() -> None:
    pdf = render(job_title="Backend \U0001f680 \u0928\u092e\u0938\u094d\u0924\u0947 \u2013 \u201cSenior\u201d")
    assert pdf.startswith(b"%PDF-")
    assert 'Backend ? ?????? - "Senior"' in flat(pdf)


def test_missing_job_title_has_a_fallback() -> None:
    assert "Untitled role" in flat(render(job_title=None))


@pytest.fixture
def stored(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[dict, dict]:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    headers = register_and_login(client, "rp1@example.com")
    created = analyze(client, headers, upload_resume(client, headers), BACKEND_JD).json()
    return headers, created


def test_endpoint_returns_a_pdf_matching_the_stored_analysis(client: TestClient, stored: tuple[dict, dict]) -> None:
    headers, created = stored
    response = client.get(f"/analyses/{created['id']}/report.pdf", headers=headers)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == 'attachment; filename="careerlens-report-Role.pdf"'
    text = flat(response.content)
    assert f"{created['overall_score']:.1f}" in text
    assert "Resume: resume.pdf" in text
    for skill in created["breakdown"]["missing_skills"]:
        assert skill in text


def test_filename_cannot_be_used_to_inject_headers(client: TestClient, stored: tuple[dict, dict]) -> None:
    headers, created = stored
    hostile = 'Role"; filename="evil.exe\r\nX-Injected: 1 \u00e9\u0928'
    client.post("/analyses", headers=headers, json={
        "resume_id": created["resume_id"], "job_title": hostile, "job_description": BACKEND_JD,
    })
    listing = client.get("/analyses", headers=headers).json()
    target = next(item for item in listing if item["job_title"] == hostile)

    response = client.get(f"/analyses/{target['id']}/report.pdf", headers=headers)
    assert response.status_code == 200
    assert "x-injected" not in {name.lower() for name in response.headers}
    assert response.headers["content-disposition"] == 'attachment; filename="careerlens-report-Role-filename-evil-exe-X-Injected-1.pdf"'


def test_report_is_private(client: TestClient, stored: tuple[dict, dict]) -> None:
    _, created = stored
    bob = register_and_login(client, "rp2@example.com")
    path = f"/analyses/{created['id']}/report.pdf"

    assert client.get(path, headers=bob).status_code == 404
    assert client.get(path).status_code == 401
    assert client.get("/analyses/00000000-0000-0000-0000-000000000000/report.pdf", headers=bob).status_code == 404

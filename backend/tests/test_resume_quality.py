from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.services.resume_quality import build_quality_report, extract_bullets
from tests.test_analyses_api import register_and_login, upload_resume

TODAY = date(2026, 12, 23)

STRONG = """JANE DOE
jane@example.com | +1 415 555 0132 | linkedin.com/in/janedoe | github.com/janedoe
SUMMARY
Backend engineer with four years of experience building reliable REST services in Python and
shipping them to production on AWS, with a focus on testing and observability.
EXPERIENCE
Software Engineer | Acme Corp | Jan 2022 - Present
• Built 12 REST endpoints in FastAPI serving 3 internal teams
• Reduced p95 latency by 40% by adding Redis caching to hot queries
• Led migration of 5 services to Docker and documented the rollout
Backend Intern | Beta Labs | Jun 2021 - Dec 2021
• Wrote 30 unit tests covering the billing module
• Automated nightly reports and saved 6 hours of manual work per week
EDUCATION
B.Tech Computer Science | 2018 - 2022
SKILLS
Python, FastAPI, PostgreSQL, Docker, AWS, Git
PROJECTS
Resume matcher | Python, spaCy
• Developed a skill extractor handling 90 skills with 20 regression tests
""" + "\n".join(f"Additional supporting detail line {i} about shipping reliable services." for i in range(25))

WEAK = """John Smith
SUMMARY
I am a hard working person.
EXPERIENCE
Worked at a company where I was responsible for lots of different things including helping with whatever was needed by the team and doing tasks as they came up over time for several years without much else to say about it.
Another place from 2015 - 2016 and then 03/2019 to 2020.
"""


def category(report: dict, key: str) -> dict:
    return next(c for c in report["categories"] if c["key"] == key)


def parsed(text: str) -> dict:
    from app.services.skill_extractor import parse_resume_text

    return parse_resume_text(text)


def test_strong_resume_scores_high_with_no_contact_or_structure_issues() -> None:
    report = build_quality_report(STRONG, parsed(STRONG), TODAY)

    assert report["score"] >= 85
    assert category(report, "contact")["score"] == 15
    assert category(report, "sections")["score"] == 20
    assert category(report, "summary")["score"] == 10
    assert category(report, "dates")["score"] == 10
    assert category(report, "gaps")["status"] == "good"
    assert all(i["category"] not in {"Contact information", "Section structure"}
               for i in report["improvements"])


def test_weak_resume_reports_specific_problems() -> None:
    report = build_quality_report(WEAK, parsed(WEAK), TODAY)

    assert report["score"] < 45
    problems = " ".join(i["text"] for i in report["improvements"])
    assert "No email address" in problems
    assert "No phone number" in problems
    assert "No LinkedIn, GitHub or portfolio URL" in problems
    assert "Summary is short" in problems
    assert "No bullet points" in problems
    assert "No Education section" in problems


def test_missing_experience_section_makes_dependent_checks_not_applicable() -> None:
    text = "SKILLS\nPython\nEDUCATION\nB.Tech | 2020 - 2024\nPROJECTS\nTool | Python\n• Built a thing with 3 parts\n"
    report = build_quality_report(text, parsed(text), TODAY)

    for key in ("dates", "gaps"):
        assert category(report, key)["applicable"] is False
        assert category(report, key)["status"] == "not_applicable"
    assert report["points"]["possible"] < 100


def test_not_applicable_categories_do_not_lower_the_percentage() -> None:
    text = "SKILLS\nPython\nEDUCATION\nB.Tech | 2020 - 2024\n"
    report = build_quality_report(text, parsed(text), TODAY)
    applicable_total = sum(c["max"] for c in report["categories"] if c["applicable"])
    assert report["points"]["possible"] == applicable_total


def test_employment_gap_is_found_and_measured() -> None:
    text = (
        "EXPERIENCE\nDev | A | Jan 2018 - Dec 2018\n• Built 3 things\n"
        "Dev | B | Jan 2020 - Dec 2020\n• Built 4 things\n"
    )
    report = build_quality_report(text, parsed(text), TODAY)

    assert report["timeline"]["gaps"] == [{"start": "2019-01", "end": "2019-12", "months": 12}]
    assert category(report, "gaps")["score"] == 0


def test_short_gap_is_not_flagged() -> None:
    text = (
        "EXPERIENCE\nDev | A | Jan 2018 - Dec 2018\n• Built 3 things\n"
        "Dev | B | Mar 2019 - Dec 2019\n• Built 4 things\n"
    )
    report = build_quality_report(text, parsed(text), TODAY)
    assert report["timeline"]["gaps"] == []
    assert category(report, "gaps")["status"] == "good"


def test_mixed_date_styles_are_flagged() -> None:
    text = "EXPERIENCE\nDev | A | Jan 2018 - Dec 2018\nDev | B | 2019 - 2020\n"
    report = build_quality_report(text, parsed(text), TODAY)
    assert category(report, "dates")["score"] == 5
    assert any("mix" in i["text"] for i in report["improvements"])


def test_bullets_join_wrapped_lines_and_ignore_role_headers() -> None:
    text = "Role | Company | 2020\n• Built a service that\nhandles many requests\n• Wrote tests\nNext header\n"
    assert extract_bullets(text) == ["Built a service that handles many requests", "Wrote tests"]


def test_action_verb_and_number_checks_use_bullet_text() -> None:
    text = (
        "EXPERIENCE\nDev | A | Jan 2020 - Dec 2020\n"
        "• Responsible for the billing module\n• Helped with various tasks\n"
        "• Built 3 services\n• Tested 40 endpoints\n"
    )
    report = build_quality_report(text, parsed(text), TODAY)

    verbs = category(report, "bullets")["findings"][2]["text"]
    assert verbs.startswith("50% of bullets start with an action verb")
    assert category(report, "impact")["score"] == 10


def test_timeline_has_roles_education_and_ongoing_flags() -> None:
    report = build_quality_report(STRONG, parsed(STRONG), TODAY)
    items = report["timeline"]["items"]

    current = next(i for i in items if i["label"].startswith("Software Engineer"))
    assert current["kind"] == "experience"
    assert current["start"] == "2022-01"
    assert current["ongoing"] is True
    assert "Acme Corp" in current["label"]
    assert "Jan 2022" not in current["label"]

    degree = next(i for i in items if i["kind"] == "education")
    assert (degree["start"], degree["end"]) == ("2018-01", "2022-12")
    assert degree["ongoing"] is False


def test_future_education_end_date_is_kept_on_the_timeline() -> None:
    text = "EDUCATION\nB.Tech | 2023 - 2027\n"
    item = build_quality_report(text, parsed(text), TODAY)["timeline"]["items"][0]
    assert item["end"] == "2027-12"
    assert item["ongoing"] is True


@pytest.mark.parametrize("words", [100, 1500])
def test_length_outside_the_range_scores_zero(words: int) -> None:
    text = "SKILLS\n" + " ".join(["word"] * words)
    assert category(build_quality_report(text, parsed(text), TODAY), "length")["score"] == 0


def test_replacement_characters_are_reported() -> None:
    text = "SKILLS\nPython \ufffd\ufffd\ufffd" + "x" * 100
    report = build_quality_report(text, parsed(text), TODAY)
    assert category(report, "parser")["findings"][0]["ok"] is False


def test_quality_endpoint_returns_a_validated_report(client: TestClient, tmp_path, monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    headers = register_and_login(client, "q1@example.com")
    resume_id = upload_resume(client, headers)

    response = client.get(f"/resumes/{resume_id}/quality", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert 0 <= body["score"] <= 100
    assert {c["key"] for c in body["categories"]} >= {"contact", "sections", "bullets"}
    assert body["points"]["possible"] == sum(c["max"] for c in body["categories"] if c["applicable"])


def test_quality_endpoint_is_private(client: TestClient, tmp_path, monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    alice = register_and_login(client, "alice7@example.com")
    bob = register_and_login(client, "bob7@example.com")
    resume_id = upload_resume(client, alice)

    assert client.get(f"/resumes/{resume_id}/quality", headers=bob).status_code == 404
    assert client.get(f"/resumes/{resume_id}/quality").status_code == 401


def test_timeline_labels_are_clean() -> None:
    text = (
        "EXPERIENCE\nIntern | Acme | | May 2026 - July 2026\n"
        "EDUCATION\nBachelor of Technology\nSome University, City | 2023 - 2027 | CGPA: 7.3\n"
    )
    items = build_quality_report(text, parsed(text), TODAY)["timeline"]["items"]
    job = next(i for i in items if i["kind"] == "experience")
    degree = next(i for i in items if i["kind"] == "education")
    assert job["label"] == "Intern · Acme"
    assert degree["label"] == "Bachelor of Technology"

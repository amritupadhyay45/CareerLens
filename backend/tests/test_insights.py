from datetime import date

import pytest

from app.services.insights_service import build_insights
from app.services.job_signals import required_years, work_policy
from app.services.keyword_service import extract_job_keywords, keyword_coverage
from app.services.resume_structure import (
    experience_months,
    merge_ranges,
    parse_date_ranges,
    parse_structure,
)
from app.services.skill_extractor import count_skill_mentions, find_skill_mentions
from app.services.skills_taxonomy import (
    CASE_SENSITIVE_SKILLS,
    CATEGORY_ORDER,
    SKILL_CATEGORY,
    SKILLS,
)

TODAY = date(2026, 12, 23)

RESUME = """AMRIT KASHYAP
amrit@example.com | +91-7371890326
SUMMARY
Software developer with experience in Python and REST APIs.
EDUCATION
Bachelor of Technology | 2023 - 2027 | CGPA: 7.34
INTERNSHIP EXPERIENCE
Development Intern - PeopleXM | May 2026 - July 2026
- Validated 6 REST API endpoints in Postman
SKILLS
- Programming Languages: Python, Java
PROJECTS
AI-Integrated Student Grievance Portal | React.js, Node.js, MongoDB
- Built a portal
CERTIFICATIONS & ACTIVITIES
- Certification: Oracle Cloud
"""


def test_every_skill_has_exactly_one_category() -> None:
    all_skills = set(SKILLS) | set(CASE_SENSITIVE_SKILLS)
    assert all_skills <= set(SKILL_CATEGORY), all_skills - set(SKILL_CATEGORY)
    assert set(SKILL_CATEGORY.values()) <= set(CATEGORY_ORDER)


def test_skill_mentions_have_correct_offsets_and_counts() -> None:
    text = "Python and python again, plus FastAPI."
    mentions = find_skill_mentions(text)
    for mention in mentions:
        assert text[mention.start : mention.end].lower() in {"python", "fastapi"}
    assert count_skill_mentions(text) == {"Python": 2, "FastAPI": 1}


def test_sections_are_detected_and_sentences_are_not_headings() -> None:
    structure = parse_structure(RESUME)
    names = [name for name, _ in structure.headings]
    assert names == [
        "summary", "education", "experience", "skills", "projects", "certifications",
    ]
    assert "May 2026" in structure.sections["experience"]
    assert "CGPA" in structure.sections["education"]
    # The project title line must stay content, not become a heading.
    assert "Grievance Portal" in structure.sections["projects"]


def test_prose_starting_with_a_heading_word_is_not_a_heading() -> None:
    structure = parse_structure("SKILLS\nExperience in Python and Java building APIs.\n")
    assert [name for name, _ in structure.headings] == ["skills"]


def test_date_ranges_with_months_are_inclusive() -> None:
    [only] = parse_date_ranges("Intern | May 2026 - July 2026", TODAY)
    assert only.end - only.start + 1 == 3


def test_present_ends_today_and_future_ranges_are_clamped() -> None:
    [current] = parse_date_ranges("Engineer | Jan 2026 - Present", TODAY)
    assert current.end - current.start + 1 == 12
    [clamped] = parse_date_ranges("Student | 2023 - 2027", TODAY)
    assert clamped.end == TODAY.year * 12 + TODAY.month - 1


def test_overlapping_ranges_are_not_double_counted() -> None:
    ranges = parse_date_ranges("Jan 2020 - Dec 2020\nJun 2020 - Mar 2021", TODAY)
    assert merge_ranges(ranges) == [(2020 * 12, 2021 * 12 + 2)]


def test_education_dates_do_not_count_as_experience() -> None:
    months = experience_months(parse_structure(RESUME), TODAY)
    assert months == 3


def test_experience_is_unknown_without_an_experience_section() -> None:
    assert experience_months(parse_structure("SKILLS\nPython\nEDUCATION\n2020 - 2024"), TODAY) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("We need 3+ years of experience with Python.", 3),
        ("Requires 2-4 years of relevant experience.", 2),
        ("5+ years experience in backend, 2+ years of AWS experience", 5),
        ("Our company was founded 10 years ago.", None),
        ("No numbers here.", None),
    ],
)
def test_required_years(text: str, expected: int | None) -> None:
    assert required_years(text) == expected


def test_work_policy_detection() -> None:
    assert work_policy("This is a hybrid role, remote Fridays.") == ["remote", "hybrid"]
    assert work_policy("On-site in Pune.") == ["on-site"]
    assert work_policy("Great team.") == []


def test_keywords_skip_filler_and_cover_non_taxonomy_terms() -> None:
    job = (
        "We are looking for an engineer with strong experience in Kafka, "
        "distributed systems and observability. Kafka and observability matter most."
    )
    keywords = extract_job_keywords(job)
    assert "kafka" in keywords
    assert "observability" in keywords
    assert "experience" not in keywords
    assert "team" not in keywords


def test_keywords_ignore_words_already_counted_as_skills() -> None:
    job = (
        "Requirements: Python, REST APIs, data structures and Kafka. "
        "Kafka experience matters. Hybrid role, building platforms."
    )
    keywords = extract_job_keywords(job)
    assert "kafka" in keywords
    for skill_fragment in ("python", "rest", "api", "data", "structure"):
        assert skill_fragment not in keywords
    for filler in ("requirement", "requirements", "building", "hybrid"):
        assert filler not in keywords


def test_keyword_coverage_matches_by_lemma() -> None:
    job = "Own our Kafka pipelines, observability dashboards and alerting tooling."
    coverage = keyword_coverage(job, "Built a Kafka pipeline and wrote dashboards.")
    assert "pipeline" in coverage["matched"]
    assert "dashboard" in coverage["matched"]
    assert "kafka" in coverage["matched"]
    assert "observability" in coverage["missing"]
    assert coverage["total"] == len(coverage["matched"]) + len(coverage["missing"])


def test_keyword_score_is_none_when_too_few_keywords() -> None:
    assert keyword_coverage("Python.", "Python developer")["score"] is None


def test_build_insights_structure_and_consistency() -> None:
    job = (
        "Backend role needing 3+ years of experience. Build REST APIs in Python and "
        "FastAPI, deploy with Docker and Kubernetes. Hybrid."
    )
    insights = build_insights(
        resume_text=RESUME,
        resume_skills=["Python", "Java", "REST APIs", "Postman", "MongoDB"],
        stated_years=None,
        job_description=job,
        matched=["Python", "REST APIs"],
        missing=["FastAPI", "Docker", "Kubernetes"],
        today=TODAY,
    )

    statuses = {row["skill"]: row["status"] for row in insights["skill_table"]}
    assert statuses["Python"] == "matched"
    assert statuses["Docker"] == "missing"
    assert statuses["Postman"] == "unrequired"
    assert insights["skill_split"] == {"matched": 2, "missing": 3, "unrequired": 3}

    python_row = next(r for r in insights["skill_table"] if r["skill"] == "Python")
    assert python_row["job_count"] == 1
    assert python_row["resume_count"] >= 2

    backend = next(c for c in insights["category_coverage"] if c["category"] == "Backend")
    assert (backend["required"], backend["matched"]) == (2, 1)

    experience = insights["experience"]
    assert experience["required_years"] == 3
    assert experience["resume_years"] == 0.2
    assert experience["basis"] == "dated roles"
    assert experience["score"] == pytest.approx(0.067, abs=0.001)
    assert insights["job_signals"]["work_policy"] == ["hybrid"]

    for span in insights["job_highlights"]:
        assert job[span["start"] : span["end"]].lower() in {
            "rest apis", "python", "fastapi", "docker", "kubernetes",
        }
        assert span["status"] == ("matched" if span["skill"] in {"Python", "REST APIs"} else "missing")


def test_experience_score_is_none_when_the_job_states_no_years() -> None:
    insights = build_insights(
        resume_text=RESUME,
        resume_skills=["Python"],
        stated_years=None,
        job_description="Build things in Python.",
        matched=["Python"],
        missing=[],
        today=TODAY,
    )
    assert insights["experience"]["score"] is None
    assert "does not state" in insights["experience"]["note"]


def test_keywords_skip_place_names_and_nice_to_have_lines() -> None:
    job = (
        "Backend role in Bengaluru, India.\n"
        "You will own observability dashboards and alerting.\n"
        "Familiarity with Kafka message queues is a plus."
    )
    default = extract_job_keywords(job)
    required_only = extract_job_keywords(job, skip_optional=True)

    assert "bengaluru" not in default and "india" not in default
    assert "kafka" in default
    assert "observability" in required_only
    assert "kafka" not in required_only and "queue" not in required_only


def test_keyword_coverage_only_counts_required_keywords() -> None:
    job = "You will own observability dashboards.\nKafka queues are a plus."
    coverage = keyword_coverage(job, "Wrote dashboards for services.")
    assert "kafka" not in coverage["matched"] + coverage["missing"]
    assert "dashboard" in coverage["matched"] and "observability" in coverage["missing"]

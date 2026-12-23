import pytest

from app.services.optimizer_service import (
    build_facts,
    check_claims,
    new_terms,
    role_claims,
    verify_draft,
)
from app.services.skill_extractor import parse_resume_text

RESUME = """JANE DOE
jane@example.com | +1 415 555 0132 | linkedin.com/in/janedoe
SUMMARY
Backend developer who builds REST services in Python and enjoys testing.
SKILLS
Python, FastAPI, PostgreSQL, Git, Postman
EXPERIENCE
Software Engineer | Acme Corp | Jan 2022 - Present
• Built 12 REST endpoints in FastAPI serving 3 internal teams
• Wrote unit tests with Postman and fixed bugs reported by users
• Reduced report generation time by 40% after tuning PostgreSQL queries and
adding indexes to the busiest tables
PROJECTS
Resume Matcher | Python, spaCy
• Developed a skill extractor covering 90 skills with 20 regression tests
EDUCATION
B.Tech Computer Science
State University | 2018 - 2022
CERTIFICATIONS
• Oracle Cloud Foundations Associate
"""


@pytest.fixture(scope="module")
def parsed() -> dict:
    return parse_resume_text(RESUME)


def bullet(text: str, quote: str) -> dict:
    return {"text": text, "source_quote": quote}


def draft(**overrides: object) -> dict:
    base = {
        "summary": "Backend developer who builds REST services in Python with a focus on testing.",
        "skills": ["Python", "FastAPI", "PostgreSQL"],
        "experience": [
            {
                "title": "Software Engineer",
                "organization": "Acme Corp",
                "dates": "Jan 2022 - Present",
                "bullets": [
                    bullet(
                        "Built 12 REST endpoints in FastAPI used by 3 internal teams",
                        "Built 12 REST endpoints in FastAPI serving 3 internal teams",
                    )
                ],
            }
        ],
        "projects": [],
        "education": [],
        "certifications": [],
    }
    base.update(overrides)
    return base


def run(parsed: dict, **overrides: object) -> tuple[dict, dict]:
    return verify_draft(draft(**overrides), RESUME, parsed)


def first_bullet(content: dict) -> dict:
    return content["experience"][0]["bullets"][0]


def test_a_faithful_rewrite_is_kept_with_its_original(parsed: dict) -> None:
    content, report = run(parsed)

    result = first_bullet(content)
    assert result["status"] == "optimized"
    assert result["text"].startswith("Built 12 REST endpoints in FastAPI used by")
    assert result["original"] == "Built 12 REST endpoints in FastAPI serving 3 internal teams"
    assert report["reverted"] == 0 and report["dropped"] == 0


def test_an_invented_number_reverts_the_bullet_to_the_original(parsed: dict) -> None:
    content, report = run(parsed, experience=[{
        "title": "Software Engineer", "organization": "Acme Corp", "dates": "Jan 2022 - Present",
        "bullets": [bullet("Built 50 REST endpoints in FastAPI used by 3 teams",
                           "Built 12 REST endpoints in FastAPI serving 3 internal teams")],
    }])

    result = first_bullet(content)
    assert result["status"] == "kept_original"
    assert result["text"] == "Built 12 REST endpoints in FastAPI serving 3 internal teams"
    assert report["reverted"] == 1
    assert "original wording" in " ".join(report["notes"])


def test_an_invented_skill_reverts_the_bullet(parsed: dict) -> None:
    content, _ = run(parsed, experience=[{
        "title": "Software Engineer", "organization": "Acme Corp", "dates": "Jan 2022 - Present",
        "bullets": [bullet("Containerised FastAPI services with Docker and Kubernetes",
                           "Built 12 REST endpoints in FastAPI serving 3 internal teams")],
    }])
    assert first_bullet(content)["status"] == "kept_original"
    assert "Docker" not in first_bullet(content)["text"]


@pytest.mark.parametrize("quote", ["Led a team of forty engineers at Google", "Python", ""])
def test_a_bullet_that_cannot_be_traced_to_the_resume_is_dropped(parsed: dict, quote: str) -> None:
    content, report = run(parsed, experience=[{
        "title": "Software Engineer", "organization": "Acme Corp", "dates": "Jan 2022 - Present",
        "bullets": [bullet("Led engineers to deliver results", quote)],
    }])
    assert content["experience"][0]["bullets"] == []
    assert report["dropped"] == 1


def test_a_truncated_quote_reverts_to_the_complete_original_bullet(parsed: dict) -> None:
    content, _ = run(parsed, experience=[{
        "title": "Software Engineer", "organization": "Acme Corp", "dates": "Jan 2022 - Present",
        "bullets": [bullet("Cut report time by 99% with indexes",
                           "Reduced report generation time by 40% after tuning PostgreSQL queries")],
    }])
    result = first_bullet(content)
    assert result["status"] == "kept_original"
    assert result["text"].endswith("adding indexes to the busiest tables")


def test_unchanged_wording_is_marked_as_kept(parsed: dict) -> None:
    same = "Wrote unit tests with Postman and fixed bugs reported by users"
    content, _ = run(parsed, experience=[{
        "title": "Software Engineer", "organization": "Acme Corp", "dates": "Jan 2022 - Present",
        "bullets": [bullet(same, same)],
    }])
    assert first_bullet(content)["status"] == "kept_original"


def test_an_unsupported_years_claim_replaces_the_summary(parsed: dict) -> None:
    content, report = run(parsed, summary="Backend developer with 5 years of experience in Python.")
    assert content["summary"].startswith("Backend developer who builds REST services")
    assert report["reverted"] == 1


def test_an_invented_skill_in_the_summary_replaces_it(parsed: dict) -> None:
    content, _ = run(parsed, summary="Backend developer skilled in Kubernetes and Python.")
    assert "Kubernetes" not in content["summary"]


def test_new_wording_is_flagged_not_removed(parsed: dict) -> None:
    content, report = run(parsed, summary="Backend developer building scalable, robust REST services in Python.")
    assert "scalable" in content["summary_new_terms"]
    assert content["summary"].startswith("Backend developer building scalable")
    assert report["flagged"] >= 1


def test_wording_already_in_the_resume_is_not_flagged(parsed: dict) -> None:
    facts = build_facts(RESUME, parsed)
    assert new_terms("Wrote unit tests for REST endpoints in FastAPI", facts) == []
    assert check_claims("Built 12 REST endpoints serving 3 teams", facts) == []


def test_entries_with_an_unknown_title_are_removed(parsed: dict) -> None:
    content, report = run(parsed, experience=[
        {"title": "Chief Technology Officer", "organization": "Acme Corp", "dates": "", "bullets": []},
        {"title": "Software Engineer", "organization": "Acme Corp", "dates": "Jan 2022 - Present", "bullets": []},
    ])
    assert [e["title"] for e in content["experience"]] == ["Software Engineer"]
    assert report["dropped"] == 1


def test_an_unknown_employer_or_date_is_blanked(parsed: dict) -> None:
    content, report = run(parsed, experience=[{
        "title": "Software Engineer", "organization": "Google", "dates": "2015 - 2020", "bullets": [],
    }])
    entry = content["experience"][0]
    assert (entry["organization"], entry["dates"]) == ("", "")
    assert "left blank" in " ".join(report["notes"])


def test_skills_not_on_the_resume_are_removed_and_deduplicated(parsed: dict) -> None:
    content, _ = run(parsed, skills=["Python", "Kubernetes", "python", "FastAPI", "Terraform"])
    assert content["skills"] == ["Python", "FastAPI"]


def test_certifications_must_appear_in_the_resume(parsed: dict) -> None:
    content, _ = run(parsed, certifications=["Oracle Cloud Foundations Associate", "AWS Solutions Architect"])
    assert content["certifications"] == ["Oracle Cloud Foundations Associate"]


def test_education_and_projects_are_verified_the_same_way(parsed: dict) -> None:
    content, _ = run(
        parsed,
        projects=[
            {"name": "Resume Matcher", "technologies": "Python, spaCy", "bullets": [
                bullet("Developed a skill extractor covering 90 skills", "Developed a skill extractor covering 90 skills with 20 regression tests"),
                bullet("Developed a skill extractor covering 900 skills", "Developed a skill extractor covering 90 skills with 20 regression tests"),
            ]},
            {"name": "Imaginary Startup", "technologies": "", "bullets": []},
        ],
        education=[{"degree": "B.Tech Computer Science", "institution": "State University", "dates": "2018 - 2022", "details": ""},
                   {"degree": "PhD Physics", "institution": "MIT", "dates": "", "details": ""}],
    )
    assert [p["name"] for p in content["projects"]] == ["Resume Matcher"]
    assert [b["status"] for b in content["projects"][0]["bullets"]] == ["optimized", "kept_original"]
    assert [e["degree"] for e in content["education"]] == ["B.Tech Computer Science"]


def test_header_comes_from_the_resume_not_the_model(parsed: dict) -> None:
    content, _ = run(parsed)
    header = content["header"]
    assert header["email"] == "jane@example.com"
    assert header["phone"] == "+1 415 555 0132"
    assert header["links"] == ["linkedin.com/in/janedoe"]
    assert header["name"] == "JANE DOE"


def test_a_clean_draft_reports_that_everything_matched(parsed: dict) -> None:
    _, report = run(parsed, summary=parsed_summary())
    assert report["notes"] == ["Every item was matched to your resume."]


def parsed_summary() -> str:
    return "Backend developer who builds REST services in Python and enjoys testing."


def test_a_newly_introduced_leadership_verb_is_flagged(parsed: dict) -> None:
    content, report = run(parsed, experience=[{
        "title": "Software Engineer", "organization": "Acme Corp", "dates": "Jan 2022 - Present",
        "bullets": [bullet("Led the build of 12 REST endpoints in FastAPI for 3 internal teams",
                           "Built 12 REST endpoints in FastAPI serving 3 internal teams")],
    }])
    result = first_bullet(content)
    assert result["status"] == "optimized"
    assert "led (role claim)" in result["new_terms"]
    assert report["flagged"] >= 1


def test_a_leadership_verb_already_in_the_original_is_not_flagged() -> None:
    assert role_claims("Led the migration of 5 services", "Led migration of 5 services") == []
    assert role_claims("Built a service", "Built a service") == []
    assert role_claims("Managed and owned the rollout", "Wrote the rollout plan") == [
        "managed (role claim)",
        "owned (role claim)",
    ]


def test_a_date_field_must_contain_a_real_date(parsed: dict) -> None:
    resume = RESUME.replace("State University | 2018 - 2022", "State University | Final-year")
    content, report = verify_draft(
        draft(education=[{
            "degree": "B.Tech Computer Science", "institution": "State University",
            "dates": "Final-year", "details": "",
        }]),
        resume,
        parsed,
    )
    assert content["education"][0]["dates"] == ""
    assert "left blank" in " ".join(report["notes"])

    ok, _ = run(parsed, education=[{
        "degree": "B.Tech Computer Science", "institution": "State University",
        "dates": "2018 - 2022", "details": "",
    }])
    assert ok["education"][0]["dates"] == "2018 - 2022"

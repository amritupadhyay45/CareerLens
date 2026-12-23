from datetime import date

import pytest

from app.services.job_requirements import (
    classify_lines,
    education_requirement,
    education_score,
    resume_education,
    split_skills,
)

TODAY = date(2026, 12, 23)


def test_phrases_that_mark_a_line_optional() -> None:
    text = "\n".join([
        "Experience with Docker is a plus.",
        "Nice to have: Kubernetes",
        "AWS knowledge preferred",
        "Bonus points for GraphQL",
        "Ideally some Redis exposure",
        "You will build REST APIs.",
    ])
    assert [line.optional for line in classify_lines(text)] == [True, True, True, True, True, False]


def test_the_plain_word_plus_does_not_make_a_line_optional() -> None:
    skills = split_skills("Strong Python plus SQL required.")
    assert skills == (["Python", "SQL"], [])


def test_a_nice_to_have_heading_covers_the_lines_below_until_the_next_heading() -> None:
    text = "\n".join([
        "Requirements",
        "- Python and FastAPI",
        "Nice to have",
        "- Docker",
        "- Kubernetes",
        "Benefits",
        "- Free lunch and AWS credits",
    ])
    required, optional = split_skills(text)
    assert required == ["Python", "FastAPI", "AWS"]
    assert optional == ["Docker", "Kubernetes"]


def test_a_skill_in_both_a_required_and_an_optional_line_is_required() -> None:
    text = "You must know Docker.\nKubernetes and Docker experience is a plus."
    assert split_skills(text) == (["Docker"], ["Kubernetes"])


def test_split_skills_keeps_taxonomy_order_and_handles_no_skills() -> None:
    required, _ = split_skills("We need React, then Python, then Git.")
    assert required == ["Python", "React", "Git"]
    assert split_skills("Bake bread every morning.") == ([], [])


@pytest.mark.parametrize(
    ("text", "level"),
    [
        ("Bachelor's degree in Computer Science", 2),
        ("B.Tech in CSE required", 2),
        ("BSc or BS in a technical field", 2),
        ("Master's degree required", 3),
        ("MBA", 3),
        ("PhD in statistics", 4),
        ("Diploma in IT", 1),
        ("Bachelor's or Master's degree", 2),
        ("No degree is mentioned", None),
        ("We value being on time", None),
    ],
)
def test_degree_level_in_a_posting(text: str, level: int | None) -> None:
    assert education_requirement(text)["level"] == level


def test_optional_degree_lines_are_ignored() -> None:
    text = "Bachelor's degree in computer science.\nA PhD is a plus."
    assert education_requirement(text)["level"] == 2


def test_fields_of_study_and_the_or_related_escape_hatch() -> None:
    ask = education_requirement("Bachelor's degree in Computer Science or a related field.")
    assert ask["fields"] == ["computer science"] and ask["or_related"] is True

    strict = education_requirement("Master's degree in Statistics.")
    assert strict["fields"] == ["data and mathematics"] and strict["or_related"] is False

    assert education_requirement("Great culture, free snacks.") == {
        "level": None, "fields": [], "or_related": False,
    }


def test_resume_education_reads_level_field_and_progress() -> None:
    finished = resume_education("B.Tech Computer Science | 2018 - 2022", TODAY)
    assert finished == {"level": 2, "fields": ["computer science"], "in_progress": False}

    ongoing = resume_education("Bachelor of Technology – Computer Science and Engineering | 2023–2027", TODAY)
    assert ongoing["level"] == 2 and ongoing["in_progress"] is True
    assert set(ongoing["fields"]) == {"computer science", "engineering"}

    assert resume_education("MBA | 2015 - 2017\nB.Com | 2012 - 2015", TODAY)["level"] == 3
    assert resume_education("", TODAY) == {"level": None, "fields": [], "in_progress": False}


def resume(level: int | None, fields: list[str], in_progress: bool = False) -> dict:
    return {"level": level, "fields": fields, "in_progress": in_progress}


def req(level: int | None, fields: list[str] | None = None, or_related: bool = False) -> dict:
    return {"level": level, "fields": fields or [], "or_related": or_related}


def test_no_stated_requirement_means_not_measurable() -> None:
    value, text = education_score(req(None), resume(2, ["computer science"]))
    assert value is None and "does not state" in text


@pytest.mark.parametrize(
    ("requirement", "candidate", "expected"),
    [
        (req(2), resume(2, []), 1.0),
        (req(2), resume(3, []), 1.0),
        (req(2), resume(2, [], in_progress=True), 0.75),
        (req(3), resume(2, []), 0.5),
        (req(4), resume(2, []), 0.0),
        (req(2), resume(None, []), 0.0),
        (req(2, ["computer science"]), resume(2, ["computer science"]), 1.0),
        (req(2, ["computer science"]), resume(2, ["business"]), 0.5),
        (req(2, ["computer science"], or_related=True), resume(2, ["business"]), 0.75),
        (req(None, ["design"]), resume(2, ["business"]), 0.0),
        (req(None, ["design"], or_related=True), resume(2, ["business"]), 0.5),
        (req(2, ["computer science"]), resume(2, ["computer science", "engineering"], in_progress=True), 0.875),
    ],
)
def test_education_score_rules(requirement: dict, candidate: dict, expected: float) -> None:
    value, text = education_score(requirement, candidate)
    assert value == pytest.approx(expected)
    assert text.endswith(".") and text[0].isupper()


def test_the_explanation_names_what_was_compared() -> None:
    _, text = education_score(req(2, ["computer science"]), resume(2, ["computer science"], in_progress=True))
    assert "bachelor's degree" in text and "in progress" in text and "field of study matches" in text


def test_a_short_optional_sentence_does_not_turn_the_lines_below_it_optional() -> None:
    text = "Docker experience preferred\nYou will build REST APIs with Python."
    assert [line.optional for line in classify_lines(text)] == [True, False]
    assert split_skills(text) == (["Python", "REST APIs"], ["Docker"])


def test_an_inline_label_does_not_switch_the_section() -> None:
    text = "Nice to have: Kubernetes\nYou will deploy with Docker."
    assert split_skills(text) == (["Docker"], ["Kubernetes"])


def test_requirement_headings_end_an_optional_section() -> None:
    text = "Preferred Qualifications\n- Redis\nRequirements:\n- PostgreSQL"
    assert split_skills(text) == (["PostgreSQL"], ["Redis"])


def test_the_field_explanation_says_what_the_resume_actually_shows() -> None:
    _, none_found = education_score(req(None, ["computer science"]), resume(None, []))
    assert "your resume shows no field of study" in none_found

    _, different = education_score(req(None, ["design"], or_related=True), resume(2, ["business"]))
    assert "your resume shows business, so half credit" in different

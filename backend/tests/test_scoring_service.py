import random
from dataclasses import replace

import pytest

from app.services.scoring_service import (
    FIT_POINTS,
    LABELS,
    WEIGHTS,
    ScoringInputs,
    combine,
    score,
)


def make(**overrides: object) -> ScoringInputs:
    base = ScoringInputs(
        required_skills=["Python", "Docker"],
        optional_skills=["Redis"],
        resume_skills={"Python"},
        related_skills={},
        keyword_matched=["backend"],
        keyword_missing=["observability"],
        required_years=2,
        resume_years=1.0,
        applied_skills={"Python"},
        education_value=1.0,
        education_detail="Degree matches.",
        structure_value=0.8,
        semantic_value=0.5,
    )
    return replace(base, **overrides)


def component(result: dict, key: str) -> dict:
    return next(c for c in result["components"] if c["key"] == key)


def test_the_weights_are_the_six_agreed_numbers_and_total_100() -> None:
    assert WEIGHTS == {
        "keywords": 30, "skills": 25, "experience": 20, "education": 10, "structure": 10, "semantic": 5,
    }
    assert sum(WEIGHTS.values()) == 100 and FIT_POINTS == 90
    assert set(LABELS) == set(WEIGHTS)


def test_a_worked_example_matches_the_hand_calculation() -> None:
    result = score(make())

    # keywords 2/4 = 0.5; skills 1/2.5 = 0.4; experience (0.5 + 0.5)/2 = 0.5;
    # education 1.0; structure 0.8; semantic 0.5
    assert component(result, "keywords")["value"] == 0.5
    assert component(result, "skills")["value"] == 0.4
    assert component(result, "experience")["value"] == 0.5
    assert result["overall"] == pytest.approx(30 * 0.5 + 25 * 0.4 + 20 * 0.5 + 10 * 1.0 + 10 * 0.8 + 5 * 0.5)
    assert result["overall"] == 55.5
    assert result["notes"] == []
    assert {c["key"]: c["weight_used"] for c in result["components"]} == {k: float(v) for k, v in WEIGHTS.items()}


def test_component_points_add_up_to_the_overall_score() -> None:
    result = score(make())
    assert sum(c["points"] for c in result["components"]) == pytest.approx(result["overall"], abs=0.3)
    assert [c["key"] for c in result["components"]] == list(WEIGHTS)


def test_everything_perfect_scores_100_and_everything_zero_scores_0() -> None:
    perfect = make(
        resume_skills={"Python", "Docker", "Redis"}, keyword_missing=[], required_years=1,
        resume_years=3.0, applied_skills={"Python", "Docker"}, structure_value=1.0, semantic_value=1.0,
    )
    assert score(perfect)["overall"] == 100.0

    empty = make(
        resume_skills=set(), keyword_matched=[], resume_years=0.0, applied_skills=set(),
        education_value=0.0, structure_value=0.0, semantic_value=0.0,
    )
    assert score(empty)["overall"] == 0.0


def test_an_unmeasurable_component_shares_its_weight_but_structure_stays_at_10() -> None:
    result = score(make(education_value=None, education_detail="The job description does not state a degree or field of study."))

    assert component(result, "education")["value"] is None
    assert component(result, "education")["weight_used"] == 0.0
    assert component(result, "structure")["weight_used"] == 10.0
    used = {c["key"]: c["weight_used"] for c in result["components"]}
    assert used["keywords"] == pytest.approx(30 * 90 / 80, abs=0.05)
    assert sum(used.values()) == pytest.approx(100, abs=0.2)
    assert result["overall"] == pytest.approx(50.1875, abs=0.06)
    assert "Not measurable for this posting: Education relevance" in result["notes"][0]


def test_a_posting_that_says_little_cannot_be_carried_by_a_tidy_resume() -> None:
    sparse = make(
        required_skills=[], optional_skills=[], keyword_matched=[], keyword_missing=[],
        required_years=None, applied_skills=None, education_value=None,
        structure_value=0.9, semantic_value=0.1,
    )
    result = score(sparse)

    assert [c["key"] for c in result["components"] if c["weight_used"] > 0] == ["structure", "semantic"]
    assert component(result, "semantic")["weight_used"] == 90.0
    assert result["overall"] == pytest.approx(0.9 * 0.1 * 100 + 10 * 0.9)
    assert result["overall"] == 18.0
    assert any("Only semantic similarity" in note for note in result["notes"])


def test_related_skills_earn_half_credit() -> None:
    result = score(make(optional_skills=[], related_skills={"Docker": 0.7}))
    assert component(result, "skills")["value"] == 0.75
    assert "1 more earn half credit" in component(result, "skills")["detail"]


@pytest.mark.parametrize(
    ("resume_skills", "expected"),
    [({"Python", "Redis"}, 1.0), ({"Python"}, 1 / 1.5), ({"Redis"}, 0.5 / 1.5), (set(), 0.0)],
)
def test_nice_to_have_skills_count_at_half_weight(resume_skills: set[str], expected: float) -> None:
    result = score(make(required_skills=["Python"], optional_skills=["Redis"], resume_skills=resume_skills))
    assert component(result, "skills")["value"] == pytest.approx(expected, abs=0.001)


def test_no_known_skills_leaves_the_skills_component_unmeasured() -> None:
    result = score(make(required_skills=[], optional_skills=[]))
    assert component(result, "skills")["value"] is None
    assert "No known skills" in component(result, "skills")["detail"]


@pytest.mark.parametrize(("matched", "missing", "measurable"), [(["a"], ["b"], False), (["a", "b"], ["c"], True)])
def test_keywords_need_at_least_three_terms(matched: list[str], missing: list[str], measurable: bool) -> None:
    result = score(make(required_skills=[], optional_skills=[], keyword_matched=matched, keyword_missing=missing))
    assert (component(result, "keywords")["value"] is not None) is measurable


def test_keywords_combine_required_skills_and_other_terms() -> None:
    result = score(make())
    keywords = component(result, "keywords")
    assert keywords["matched"] == ["Python", "backend"]
    assert keywords["missing"] == ["Docker", "observability"]
    assert "2 of 4 required terms" in keywords["detail"]


@pytest.mark.parametrize(
    ("years_have", "years_need", "applied", "expected"),
    [
        (5.0, 2, {"Python", "Docker"}, 1.0),
        (1.0, 2, {"Python", "Docker"}, 0.75),
        (None, 2, {"Python"}, 0.5),
        (1.0, None, {"Python"}, 0.5),
        (1.0, 2, None, 0.5),
        (0.0, 2, set(), 0.0),
    ],
)
def test_experience_blends_years_and_applied_skills(
    years_have: float | None, years_need: int | None, applied: set[str] | None, expected: float
) -> None:
    result = score(make(resume_years=years_have, required_years=years_need, applied_skills=applied))
    assert component(result, "experience")["value"] == pytest.approx(expected)


def test_experience_is_not_measurable_without_years_or_required_skills_to_check() -> None:
    result = score(make(required_years=None, applied_skills=None))
    assert component(result, "experience")["value"] is None
    assert component(result, "experience")["detail"].startswith("Not measurable")


def test_missing_dated_roles_are_explained_not_scored_as_zero_years() -> None:
    result = score(make(resume_years=None, applied_skills=None))
    experience = component(result, "experience")
    assert experience["value"] is None
    assert "no dated roles could be read" in experience["detail"]


def test_potential_overall_equals_the_score_if_every_missing_skill_were_on_the_resume() -> None:
    inputs = make()
    result = score(inputs)
    covered = score(replace(inputs, resume_skills={"Python", "Docker", "Redis"}))

    assert result["potential_overall"] == covered["overall"]
    assert result["potential_overall"] > result["overall"]


def test_no_potential_when_nothing_is_missing() -> None:
    assert score(make(resume_skills={"Python", "Docker", "Redis"}))["potential_overall"] is None
    assert score(make(required_skills=[], optional_skills=[]))["potential_overall"] is None


def test_adding_a_matching_skill_never_lowers_the_score() -> None:
    inputs = make(required_skills=["Python", "Docker", "AWS"], optional_skills=["Redis"], resume_skills=set())
    previous = score(inputs)["overall"]
    for skill in ("Python", "Docker", "AWS", "Redis"):
        inputs = replace(inputs, resume_skills=inputs.resume_skills | {skill})
        current = score(inputs)["overall"]
        assert current >= previous
        previous = current


def test_scores_always_stay_between_0_and_100() -> None:
    rng = random.Random(7)
    pool = ["Python", "Docker", "AWS", "Redis", "Git", "SQL"]
    for _ in range(300):
        required = rng.sample(pool, rng.randint(0, 4))
        optional = [s for s in rng.sample(pool, rng.randint(0, 2)) if s not in required]
        result = score(ScoringInputs(
            required_skills=required, optional_skills=optional,
            resume_skills=set(rng.sample(pool, rng.randint(0, 6))),
            related_skills={s: 0.7 for s in rng.sample(pool, rng.randint(0, 2))},
            keyword_matched=["k"] * rng.randint(0, 4), keyword_missing=["m"] * rng.randint(0, 4),
            required_years=rng.choice([None, 1, 3, 10]), resume_years=rng.choice([None, 0.0, 0.5, 4.0]),
            applied_skills=rng.choice([None, set(), set(pool[:3])]),
            education_value=rng.choice([None, 0.0, 0.5, 1.0]), education_detail="x",
            structure_value=rng.random(), semantic_value=rng.random(),
        ))
        assert 0.0 <= result["overall"] <= 100.0
        assert result["potential_overall"] is None or result["potential_overall"] >= result["overall"] - 0.05


def test_combine_weights_always_total_100() -> None:
    for gaps in (set(), {"education"}, {"education", "keywords"}, {"keywords", "skills", "experience", "education"}):
        values = {key: (None if key in gaps else 0.5) for key in WEIGHTS}
        overall, used = combine(values)
        assert sum(used.values()) == pytest.approx(100)
        assert overall == pytest.approx(50.0)

"""The explainable, ATS-style match score (scoring version 2).

Six components, each a number between 0 and 1 computed by a stated rule:

    keywords    30   share of the posting's required terms found in the resume
    skills      25   share of the posting's skills found, nice-to-haves at half weight,
                     related skills at half credit
    experience  20   years of experience vs. the years asked for, and whether the
                     required skills appear in the Experience / Projects sections
    education   10   degree level and field of study vs. what the posting asks for
    structure   10   the resume quality checklist score (formatting, not job fit)
    semantic     5   embedding similarity between the posting and the resume

The weights are hand-chosen heuristics, not values fitted to hiring outcomes, and
this is not the score of any real applicant tracking system.

A job-fit component that cannot be measured for a posting (for example, no degree
is stated) is left out and the remaining job-fit weights are scaled up so they still
total 90. Resume structure always counts for its own 10 points, so a posting that
says little can never be dominated by how tidy the resume is.
"""

from dataclasses import dataclass, field

VERSION = 2
WEIGHTS: dict[str, int] = {
    "keywords": 30,
    "skills": 25,
    "experience": 20,
    "education": 10,
    "structure": 10,
    "semantic": 5,
}
LABELS: dict[str, str] = {
    "keywords": "Required keywords",
    "skills": "Skills",
    "experience": "Experience relevance",
    "education": "Education relevance",
    "structure": "Resume structure",
    "semantic": "Semantic similarity",
}
FIXED_COMPONENT = "structure"
OPTIONAL_SKILL_WEIGHT = 0.5
RELATED_SKILL_CREDIT = 0.5
MIN_REQUIRED_TERMS = 3
TOTAL_POINTS = sum(WEIGHTS.values())
FIT_POINTS = TOTAL_POINTS - WEIGHTS[FIXED_COMPONENT]


@dataclass
class ScoringInputs:
    required_skills: list[str]
    optional_skills: list[str]
    resume_skills: set[str]
    related_skills: dict[str, float]
    keyword_matched: list[str]
    keyword_missing: list[str]
    required_years: int | None
    resume_years: float | None
    applied_skills: set[str] | None
    education_value: float | None
    education_detail: str
    structure_value: float
    semantic_value: float


@dataclass
class _Part:
    value: float | None
    detail: str
    matched: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:] + "."


def _skills_part(inputs: ScoringInputs, covered: frozenset[str]) -> _Part:
    skills = [(s, 1.0) for s in inputs.required_skills] + [
        (s, OPTIONAL_SKILL_WEIGHT) for s in inputs.optional_skills
    ]
    if not skills:
        return _Part(None, "No known skills were found in the job description.")

    have = inputs.resume_skills | covered
    total = sum(weight for _skill, weight in skills)
    earned, found, partial = 0.0, [], 0
    missing = []
    for skill, weight in skills:
        if skill in have:
            earned += weight
            found.append(skill)
        elif skill in inputs.related_skills:
            earned += weight * RELATED_SKILL_CREDIT
            partial += 1
            missing.append(skill)
        else:
            missing.append(skill)

    detail = f"{len(found)} of {len(skills)} skills found in your resume"
    if partial:
        detail += f"; {partial} more earn half credit as related to a skill you have"
    if inputs.optional_skills:
        detail += f"; {len(inputs.optional_skills)} nice-to-have skill(s) count at half weight"
    return _Part(earned / total, detail + ".", found, missing)


def _keywords_part(inputs: ScoringInputs, covered: frozenset[str]) -> _Part:
    have = inputs.resume_skills | covered
    skills_found = [s for s in inputs.required_skills if s in have]
    skills_missing = [s for s in inputs.required_skills if s not in have]
    matched = skills_found + inputs.keyword_matched
    missing = skills_missing + inputs.keyword_missing
    total = len(matched) + len(missing)

    if total < MIN_REQUIRED_TERMS:
        return _Part(None, "The posting has too few distinctive required terms to measure.")
    return _Part(
        len(matched) / total,
        f"{len(matched)} of {total} required terms (skills and other keywords, nice-to-haves "
        "excluded) found in your resume.",
        matched,
        missing,
    )


def _experience_part(inputs: ScoringInputs) -> _Part:
    parts: list[float] = []
    notes: list[str] = []

    if inputs.required_years:
        if inputs.resume_years is None:
            notes.append(
                f"the job asks for {inputs.required_years}+ years but no dated roles could be read, "
                "so years were not scored"
            )
        else:
            parts.append(min(1.0, inputs.resume_years / inputs.required_years))
            notes.append(
                f"{inputs.resume_years} year(s) of dated experience against {inputs.required_years}+ asked"
            )

    required = set(inputs.required_skills)
    if required and inputs.applied_skills is not None:
        used = required & inputs.applied_skills
        parts.append(len(used) / len(required))
        notes.append(
            f"{len(used)} of {len(required)} required skills appear in your Experience or Projects "
            "text, not just in a skills list"
        )

    if not parts:
        reason = "; ".join(notes) or "the job states no years and no required skills were found to check"
        return _Part(None, _sentence(f"not measurable: {reason}"))
    return _Part(sum(parts) / len(parts), _sentence("; ".join(notes)))


def _values(inputs: ScoringInputs, covered: frozenset[str]) -> dict[str, _Part]:
    return {
        "keywords": _keywords_part(inputs, covered),
        "skills": _skills_part(inputs, covered),
        "experience": _experience_part(inputs),
        "education": _Part(inputs.education_value, inputs.education_detail),
        "structure": _Part(
            inputs.structure_value,
            f"Resume checklist score {inputs.structure_value * 100:.0f}/100. This measures formatting "
            "and structure, not how well you fit the job.",
        ),
        "semantic": _Part(
            inputs.semantic_value,
            "Embedding similarity between the posting and your resume, rescaled to 0-100%.",
        ),
    }


def combine(values: dict[str, float | None]) -> tuple[float, dict[str, float]]:
    """(overall points, weight used per measurable component)."""
    measurable = [k for k in WEIGHTS if k != FIXED_COMPONENT and values.get(k) is not None]
    measurable_points = sum(WEIGHTS[k] for k in measurable)

    used: dict[str, float] = {FIXED_COMPONENT: float(WEIGHTS[FIXED_COMPONENT])}
    for key in measurable:
        used[key] = WEIGHTS[key] * FIT_POINTS / measurable_points  # measurable_points > 0 here
    overall = sum(weight * (values[key] or 0.0) for key, weight in used.items())
    return overall, used


def score(inputs: ScoringInputs) -> dict:
    parts = _values(inputs, frozenset())
    overall, used = combine({key: part.value for key, part in parts.items()})

    missing_skills = frozenset(
        s for s in inputs.required_skills + inputs.optional_skills if s not in inputs.resume_skills
    )
    potential = None
    if missing_skills:
        hypothetical = _values(inputs, missing_skills)
        potential, _ = combine({key: part.value for key, part in hypothetical.items()})

    components = []
    for key in WEIGHTS:
        part = parts[key]
        weight_used = used.get(key, 0.0)
        components.append(
            {
                "key": key,
                "label": LABELS[key],
                "nominal_weight": WEIGHTS[key],
                "weight_used": round(weight_used, 1),
                "value": None if part.value is None else round(part.value, 3),
                "points": round(weight_used * (part.value or 0.0), 1),
                "detail": part.detail,
                "matched": part.matched,
                "missing": part.missing,
            }
        )

    left_out = [LABELS[k] for k in WEIGHTS if parts[k].value is None]
    notes = []
    if left_out:
        notes.append(
            f"Not measurable for this posting: {', '.join(left_out)}. Their weight was shared "
            f"among the other job-fit components so those still add up to {FIT_POINTS} points."
        )
    if [k for k in used if k not in (FIXED_COMPONENT, "semantic")] == []:
        notes.append(
            "Only semantic similarity could be measured for the job-fit part, so the score is "
            "less reliable than usual."
        )

    return {
        "version": VERSION,
        "overall": round(overall, 1),
        "potential_overall": None if potential is None else round(potential, 1),
        "components": components,
        "notes": notes,
    }

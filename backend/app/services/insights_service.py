"""Extra, deterministic analytics shown beside the match score.

None of these values feed into `overall_score`; they explain it. Every field
is derived from the stored resume text and the pasted job description.
"""

from datetime import date

from app.services.job_signals import required_years, work_policy
from app.services.keyword_service import keyword_coverage
from app.services.resume_structure import experience_months, parse_structure
from app.services.skill_extractor import count_skill_mentions, find_skill_mentions
from app.services.skills_taxonomy import CATEGORY_ORDER, SKILL_CATEGORY

TABLE_LIMIT = 60
MONTHS_PER_YEAR = 12


def _skill_table(
    job_skills: list[str],
    matched: set[str],
    resume_skills: list[str],
    resume_counts: dict[str, int],
    job_counts: dict[str, int],
) -> list[dict]:
    rows = [
        {
            "skill": skill,
            "category": SKILL_CATEGORY.get(skill, "Other"),
            "resume_count": resume_counts.get(skill, 0),
            "job_count": job_counts.get(skill, 0),
            "status": "matched" if skill in matched else "missing",
        }
        for skill in job_skills
    ]
    rows.sort(key=lambda row: (-row["job_count"], row["skill"]))

    required = set(job_skills)
    extras = [
        {
            "skill": skill,
            "category": SKILL_CATEGORY.get(skill, "Other"),
            "resume_count": resume_counts.get(skill, 0),
            "job_count": 0,
            "status": "unrequired",
        }
        for skill in resume_skills
        if skill not in required
    ]
    extras.sort(key=lambda row: (-row["resume_count"], row["skill"]))
    return (rows + extras)[:TABLE_LIMIT]


def _category_coverage(job_skills: list[str], matched: set[str], resume_skills: list[str]) -> list[dict]:
    result = []
    resume_set = set(resume_skills)
    for category in CATEGORY_ORDER:
        required = [s for s in job_skills if SKILL_CATEGORY.get(s) == category]
        have = [s for s in resume_set if SKILL_CATEGORY.get(s) == category]
        if not required and not have:
            continue
        hit = [s for s in required if s in matched]
        result.append(
            {
                "category": category,
                "required": len(required),
                "matched": len(hit),
                "resume_total": len(have),
                "coverage": round(len(hit) / len(required), 3) if required else None,
            }
        )
    return result


def _experience(
    resume_text: str, stated_years: int | None, job_description: str, today: date
) -> dict:
    months = experience_months(parse_structure(resume_text), today)
    if months is not None:
        resume_years: float | None = round(months / MONTHS_PER_YEAR, 1)
        basis = "dated roles"
    elif stated_years is not None:
        resume_years = float(stated_years)
        basis = "stated in resume"
    else:
        resume_years, basis = None, None

    needed = required_years(job_description)
    score = None
    if needed is not None and resume_years is not None:
        score = round(min(1.0, resume_years / needed), 3)

    if needed is None:
        note = "The job description does not state a required number of years."
    elif resume_years is None:
        note = "No dated work experience could be read from the resume."
    elif basis == "dated roles":
        note = "Estimated from dated roles in the Experience section."
    else:
        note = "Taken from a years-of-experience statement in the resume."

    return {
        "required_years": needed,
        "resume_years": resume_years,
        "basis": basis,
        "score": score,
        "note": note,
    }


def _highlights(job_description: str, matched: set[str]) -> list[dict]:
    spans: list[dict] = []
    last_end = -1
    for mention in find_skill_mentions(job_description):
        if mention.start < last_end:
            continue
        spans.append(
            {
                "start": mention.start,
                "end": mention.end,
                "skill": mention.skill,
                "status": "matched" if mention.skill in matched else "missing",
            }
        )
        last_end = mention.end
    return spans


def build_insights(
    *,
    resume_text: str,
    resume_skills: list[str],
    stated_years: int | None,
    job_description: str,
    matched: list[str],
    missing: list[str],
    today: date | None = None,
) -> dict:
    today = today or date.today()
    job_skills = matched + missing
    matched_set = set(matched)

    resume_counts = count_skill_mentions(resume_text)
    job_counts = count_skill_mentions(job_description)
    table = _skill_table(job_skills, matched_set, resume_skills, resume_counts, job_counts)

    return {
        "skill_table": table,
        "skill_split": {
            "matched": len(matched),
            "missing": len(missing),
            "unrequired": len(set(resume_skills) - set(job_skills)),
        },
        "category_coverage": _category_coverage(job_skills, matched_set, resume_skills),
        "keywords": keyword_coverage(job_description, resume_text),
        "experience": _experience(resume_text, stated_years, job_description, today),
        "job_signals": {"work_policy": work_policy(job_description)},
        "job_highlights": _highlights(job_description, matched_set),
    }

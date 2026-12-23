"""Resume-to-job matching: gathers the facts, then scores them with scoring_service.

The semantic component is, for every job-description chunk, the cosine similarity
to the closest resume chunk (a pgvector query), averaged and rescaled from
[SEMANTIC_FLOOR, SEMANTIC_CEILING] to [0, 1]. The bounds are hand-picked
heuristics, not values fitted against labelled data. The six-component formula and
its weights live in scoring_service.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.resume import Resume
from app.models.resume_chunk import ResumeChunk
from app.services.embedding_service import chunk_text, embed_texts
from app.services import scoring_service
from app.services.insights_service import build_insights
from app.services.job_requirements import education_requirement, education_score, resume_education, split_skills
from app.services.resume_quality import build_quality_report
from app.services.resume_structure import parse_structure
from app.services.skill_extractor import extract_skills, find_skill_mentions

SEMANTIC_FLOOR = 0.20
SEMANTIC_CEILING = 0.70
RELATED_SKILL_THRESHOLD = 0.60
TOP_PASSAGES = 3
MAX_JOB_CHUNKS = 40


def _rescale(value: float, floor: float, ceiling: float) -> float:
    return max(0.0, min(1.0, (value - floor) / (ceiling - floor)))


def _find_related_skills(missing: list[str], resume_skills: list[str]) -> list[dict]:
    if not missing or not resume_skills:
        return []
    vectors = embed_texts(missing + resume_skills)
    missing_vecs, resume_vecs = vectors[: len(missing)], vectors[len(missing):]

    related = []
    for skill, vec in zip(missing, missing_vecs, strict=True):
        scored = [
            (sum(a * b for a, b in zip(vec, other, strict=True)), name)
            for name, other in zip(resume_skills, resume_vecs, strict=True)
        ]
        similarity, closest = max(scored)
        if similarity >= RELATED_SKILL_THRESHOLD:
            related.append(
                {
                    "missing_skill": skill,
                    "similar_resume_skill": closest,
                    "similarity": round(similarity, 3),
                }
            )
    return related


def _best_chunk_matches(
    db: Session, resume_id: uuid.UUID, job_chunks: list[str]
) -> list[dict]:
    job_vectors = embed_texts(job_chunks)
    matches = []
    for job_chunk, job_vec in zip(job_chunks, job_vectors, strict=True):
        distance = ResumeChunk.embedding.cosine_distance(job_vec)
        row = db.execute(
            select(ResumeChunk.text, distance.label("distance"))
            .where(ResumeChunk.resume_id == resume_id)
            .order_by(distance)
            .limit(1)
        ).first()
        if row is None:
            continue
        matches.append(
            {
                "job_passage": job_chunk,
                "resume_passage": row.text,
                "similarity": round(1.0 - float(row.distance), 4),
            }
        )
    return matches


def _applied_skills(resume: Resume) -> set[str] | None:
    """Skills that appear in the Experience or Projects text (not only in a skills list)."""
    sections = parse_structure(resume.extracted_text).sections
    text = "\n".join(sections[name] for name in ("experience", "projects") if name in sections)
    return {m.skill for m in find_skill_mentions(text)} if text else None


def compute_match(db: Session, resume: Resume, job_description: str) -> dict:
    job_skills = extract_skills(job_description)
    resume_skills = list(resume.parsed_data.get("skills", []))
    resume_skill_set = set(resume_skills)

    matched = [s for s in job_skills if s in resume_skill_set]
    missing = [s for s in job_skills if s not in resume_skill_set]

    job_chunks = chunk_text(job_description)[:MAX_JOB_CHUNKS]
    matches = _best_chunk_matches(db, resume.id, job_chunks)
    raw_semantic = sum(m["similarity"] for m in matches) / len(matches) if matches else 0.0
    semantic_score = _rescale(raw_semantic, SEMANTIC_FLOOR, SEMANTIC_CEILING)

    top_passages = sorted(matches, key=lambda m: m["similarity"], reverse=True)
    insights = build_insights(
        resume_text=resume.extracted_text,
        resume_skills=resume_skills,
        stated_years=resume.parsed_data.get("years_of_experience"),
        job_description=job_description,
        matched=matched,
        missing=missing,
    )
    related = _find_related_skills(missing, resume_skills)

    required_skills, optional_skills = split_skills(job_description)
    education_value, education_detail = education_score(
        education_requirement(job_description),
        resume_education(parse_structure(resume.extracted_text).sections.get("education", "")),
    )
    scoring = scoring_service.score(
        scoring_service.ScoringInputs(
            required_skills=required_skills,
            optional_skills=optional_skills,
            resume_skills=resume_skill_set,
            related_skills={item["missing_skill"]: item["similarity"] for item in related},
            keyword_matched=insights["keywords"]["matched"],
            keyword_missing=insights["keywords"]["missing"],
            required_years=insights["experience"]["required_years"],
            resume_years=insights["experience"]["resume_years"],
            applied_skills=_applied_skills(resume),
            education_value=education_value,
            education_detail=education_detail,
            structure_value=build_quality_report(resume.extracted_text, resume.parsed_data)["score"] / 100,
            semantic_value=semantic_score,
        )
    )

    weights_used = {c["key"]: c["weight_used"] / 100 for c in scoring["components"]}
    skill_coverage = len(matched) / len(job_skills) if job_skills else None
    notes = list(scoring["notes"])
    if not job_skills:
        notes.insert(0, "No known skills were found in the job description, so skills could not be compared.")

    return {
        "overall_score": scoring["overall"],
        "scoring": scoring,
        "components": {
            "skill_coverage": {
                "value": None if skill_coverage is None else round(skill_coverage, 3),
                "weight": weights_used["skills"],
                "matched_count": len(matched),
                "required_count": len(job_skills),
            },
            "semantic_similarity": {
                "raw_cosine": round(raw_semantic, 3),
                "normalized": round(semantic_score, 3),
                "weight": weights_used["semantic"],
                "floor": SEMANTIC_FLOOR,
                "ceiling": SEMANTIC_CEILING,
            },
        },
        "matched_skills": matched,
        "missing_skills": missing,
        "related_skills": related,
        "top_matching_passages": top_passages[:TOP_PASSAGES],
        "weakest_passages": top_passages[-TOP_PASSAGES:][::-1]
        if len(top_passages) > TOP_PASSAGES
        else [],
        "notes": notes,
        "insights": insights,
    }

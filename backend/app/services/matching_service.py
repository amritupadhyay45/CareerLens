"""Resume-to-job matching with an explainable score.

overall = 100 * (SKILL_WEIGHT * skill_coverage + SEMANTIC_WEIGHT * semantic)

skill_coverage  share of the job's taxonomy skills that appear in the resume.
semantic        for every job-description chunk, cosine similarity to the
                closest resume chunk (found with a pgvector query), averaged
                and rescaled from [SEMANTIC_FLOOR, SEMANTIC_CEILING] to [0, 1].

The weights and the rescaling bounds are hand-picked heuristics, not values
fitted against labelled data. They are returned with every result so the
score can be audited.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.resume import Resume
from app.models.resume_chunk import ResumeChunk
from app.services.embedding_service import chunk_text, embed_texts
from app.services.insights_service import build_insights
from app.services.skill_extractor import extract_skills

SKILL_WEIGHT = 0.6
SEMANTIC_WEIGHT = 0.4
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


def compute_match(db: Session, resume: Resume, job_description: str) -> dict:
    job_skills = extract_skills(job_description)
    resume_skills = list(resume.parsed_data.get("skills", []))
    resume_skill_set = set(resume_skills)

    matched = [s for s in job_skills if s in resume_skill_set]
    missing = [s for s in job_skills if s not in resume_skill_set]

    job_chunks = chunk_text(job_description)[:MAX_JOB_CHUNKS]
    matches = _best_chunk_matches(db, resume.id, job_chunks)
    raw_semantic = (
        sum(m["similarity"] for m in matches) / len(matches) if matches else 0.0
    )
    semantic_score = _rescale(raw_semantic, SEMANTIC_FLOOR, SEMANTIC_CEILING)

    notes: list[str] = []
    if job_skills:
        skill_coverage = len(matched) / len(job_skills)
        skill_weight, semantic_weight = SKILL_WEIGHT, SEMANTIC_WEIGHT
    else:
        skill_coverage = None
        skill_weight, semantic_weight = 0.0, 1.0
        notes.append(
            "No known skills were found in the job description, so the score "
            "uses semantic similarity only."
        )

    overall = 100 * (
        skill_weight * (skill_coverage or 0.0) + semantic_weight * semantic_score
    )

    top_passages = sorted(matches, key=lambda m: m["similarity"], reverse=True)
    insights = build_insights(
        resume_text=resume.extracted_text,
        resume_skills=resume_skills,
        stated_years=resume.parsed_data.get("years_of_experience"),
        job_description=job_description,
        matched=matched,
        missing=missing,
    )
    return {
        "overall_score": round(overall, 1),
        "components": {
            "skill_coverage": {
                "value": None if skill_coverage is None else round(skill_coverage, 3),
                "weight": skill_weight,
                "matched_count": len(matched),
                "required_count": len(job_skills),
            },
            "semantic_similarity": {
                "raw_cosine": round(raw_semantic, 3),
                "normalized": round(semantic_score, 3),
                "weight": semantic_weight,
                "floor": SEMANTIC_FLOOR,
                "ceiling": SEMANTIC_CEILING,
            },
        },
        "matched_skills": matched,
        "missing_skills": missing,
        "related_skills": _find_related_skills(missing, resume_skills),
        "top_matching_passages": top_passages[:TOP_PASSAGES],
        "weakest_passages": top_passages[-TOP_PASSAGES:][::-1]
        if len(top_passages) > TOP_PASSAGES
        else [],
        "notes": notes,
        "insights": insights,
    }

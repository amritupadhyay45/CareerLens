"""Aggregates a user's saved analyses into dashboard data.

Everything here is derived from stored results; nothing is estimated beyond
`potential_gain`, which re-applies the documented scoring formula with skill
coverage set to 100% and the semantic score left unchanged.
"""

import uuid
from collections import Counter

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.analysis import Analysis
from app.models.resume import Resume
from app.services import application_service
from app.schemas.dashboard import (
    ApplicationPipeline,
    ActivityItem,
    AnalysisRow,
    DashboardRead,
    DashboardStats,
    LatestAnalysis,
    MissingSkill,
    ResumePerformance,
    SkillDemand,
    TrendPoint,
)

MAX_ANALYSES = 200
TREND_POINTS = 20
TOP_SKILLS = 8
ACTIVITY_ITEMS = 8
KEY_SKILLS_SHOWN = 4


def _potential_gain(breakdown: dict, overall_score: float) -> float | None:
    """Extra points if every missing skill were on the resume, everything else unchanged.

    Version-2 analyses carry this value from the scoring engine; analyses saved with
    the earlier two-part formula are recomputed with that formula.
    """
    scoring = breakdown.get("scoring")
    if scoring is not None:
        potential = scoring.get("potential_overall")
        return None if potential is None else round(max(0.0, potential - overall_score), 1)

    components = breakdown["components"]
    coverage = components["skill_coverage"]
    if coverage["value"] is None or not breakdown["missing_skills"]:
        return None
    semantic = components["semantic_similarity"]
    best_case = 100 * (coverage["weight"] * 1.0 + semantic["weight"] * semantic["normalized"])
    return round(max(0.0, best_case - overall_score), 1)


def _build_row(analysis: Analysis, resume_filename: str) -> AnalysisRow:
    breakdown = analysis.breakdown
    coverage = breakdown["components"]["skill_coverage"]
    return AnalysisRow(
        id=analysis.id,
        job_title=analysis.job_title,
        resume_id=analysis.resume_id,
        resume_filename=resume_filename,
        overall_score=analysis.overall_score,
        skill_coverage=coverage["value"],
        matched_count=coverage["matched_count"],
        required_count=coverage["required_count"],
        matched_skills=breakdown["matched_skills"][:KEY_SKILLS_SHOWN],
        missing_count=len(breakdown["missing_skills"]),
        has_recommendations=analysis.recommendations is not None,
        created_at=analysis.created_at,
    )


def _build_latest(analysis: Analysis, resume_filename: str) -> LatestAnalysis:
    breakdown = analysis.breakdown
    components = breakdown["components"]
    return LatestAnalysis(
        id=analysis.id,
        job_title=analysis.job_title,
        resume_filename=resume_filename,
        overall_score=analysis.overall_score,
        skill_coverage=components["skill_coverage"]["value"],
        semantic_score=components["semantic_similarity"]["normalized"],
        matched_count=components["skill_coverage"]["matched_count"],
        required_count=components["skill_coverage"]["required_count"],
        missing_skills=breakdown["missing_skills"][:TOP_SKILLS],
        potential_gain=_potential_gain(breakdown, analysis.overall_score),
        created_at=analysis.created_at,
    )


def build_dashboard(db: Session, user_id: uuid.UUID) -> DashboardRead:
    resumes = (
        db.query(Resume)
        .filter(Resume.user_id == user_id)
        .order_by(Resume.created_at.desc())
        .all()
    )
    filenames = {resume.id: resume.original_filename for resume in resumes}

    analyses = (
        db.query(Analysis)
        .filter(Analysis.user_id == user_id)
        .order_by(Analysis.created_at.desc())
        .limit(MAX_ANALYSES)
        .all()
    )
    total_analyses = (
        db.query(func.count(Analysis.id)).filter(Analysis.user_id == user_id).scalar() or 0
    )

    scores = [analysis.overall_score for analysis in analyses]
    stats = DashboardStats(
        analyses_count=total_analyses,
        resumes_count=len(resumes),
        average_score=round(sum(scores) / len(scores), 1) if scores else None,
        best_score=max(scores) if scores else None,
        recommendations_count=sum(1 for a in analyses if a.recommendations is not None),
    )

    rows = [_build_row(a, filenames.get(a.resume_id, "Deleted resume")) for a in analyses]
    latest = _build_latest(analyses[0], rows[0].resume_filename) if analyses else None

    trend = [
        TrendPoint(
            id=a.id,
            label=a.job_title or "Untitled role",
            score=a.overall_score,
            created_at=a.created_at,
        )
        for a in reversed(analyses[:TREND_POINTS])
    ]

    have: Counter[str] = Counter()
    missing: Counter[str] = Counter()
    for analysis in analyses:
        have.update(analysis.breakdown["matched_skills"])
        missing.update(analysis.breakdown["missing_skills"])

    demand = sorted(
        ((have[skill] + missing[skill], skill) for skill in set(have) | set(missing)),
        key=lambda item: (-item[0], item[1]),
    )
    top_required = [
        SkillDemand(skill=skill, have=have[skill], missing=missing[skill])
        for _total, skill in demand[:TOP_SKILLS]
    ]
    top_missing = [
        MissingSkill(skill=skill, count=count)
        for skill, count in sorted(missing.items(), key=lambda item: (-item[1], item[0]))[
            :TOP_SKILLS
        ]
    ]

    performance = []
    for resume in resumes:
        resume_scores = [a.overall_score for a in analyses if a.resume_id == resume.id]
        performance.append(
            ResumePerformance(
                resume_id=resume.id,
                filename=resume.original_filename,
                analyses_count=len(resume_scores),
                average_score=(
                    round(sum(resume_scores) / len(resume_scores), 1) if resume_scores else None
                ),
            )
        )

    activity = [
        ActivityItem(
            kind="analysis",
            title=a.job_title or "Untitled role",
            detail=f"Score {a.overall_score:.1f}",
            at=a.created_at,
        )
        for a in analyses
    ] + [
        ActivityItem(
            kind="resume",
            title=resume.original_filename,
            detail=f"{resume.parsed_data.get('skill_count', 0)} skills detected",
            at=resume.created_at,
        )
        for resume in resumes
    ]
    activity.sort(key=lambda item: item.at, reverse=True)

    pipeline = application_service.counts_by_status(db, user_id)

    return DashboardRead(
        stats=stats,
        latest=latest,
        trend=trend,
        top_required_skills=top_required,
        top_missing_skills=top_missing,
        resume_performance=performance,
        analyses=rows,
        recent_activity=activity[:ACTIVITY_ITEMS],
        applications=ApplicationPipeline(total=sum(pipeline.values()), by_status=pipeline),
    )

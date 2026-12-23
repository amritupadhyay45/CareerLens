import uuid

from sqlalchemy.orm import Session

from app.models.analysis import Analysis
from app.models.resume import Resume
from app.services import llm_service
from app.services.matching_service import compute_match


def create_analysis(
    db: Session, *, resume: Resume, job_title: str | None, job_description: str
) -> Analysis:
    result = compute_match(db, resume, job_description)
    analysis = Analysis(
        user_id=resume.user_id,
        resume_id=resume.id,
        job_title=job_title,
        job_description=job_description,
        overall_score=result["overall_score"],
        breakdown=result,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def rerun_analysis(db: Session, analysis: Analysis) -> Analysis:
    """Recompute the match with the current engine; stored AI text is kept."""
    resume = db.get(Resume, analysis.resume_id)
    result = compute_match(db, resume, analysis.job_description)
    analysis.overall_score = result["overall_score"]
    analysis.breakdown = result
    db.commit()
    db.refresh(analysis)
    return analysis


def generate_recommendations_for(db: Session, analysis: Analysis) -> Analysis:
    resume = db.get(Resume, analysis.resume_id)
    analysis.recommendations = llm_service.generate_recommendations(
        resume_text=resume.extracted_text,
        job_title=analysis.job_title,
        job_description=analysis.job_description,
        analysis=analysis.breakdown,
    )
    db.commit()
    db.refresh(analysis)
    return analysis


def list_analyses_for_user(db: Session, user_id: uuid.UUID) -> list[Analysis]:
    return (
        db.query(Analysis)
        .filter(Analysis.user_id == user_id)
        .order_by(Analysis.created_at.desc())
        .all()
    )


def get_analysis_for_user(
    db: Session, analysis_id: uuid.UUID, user_id: uuid.UUID
) -> Analysis | None:
    return (
        db.query(Analysis)
        .filter(Analysis.id == analysis_id, Analysis.user_id == user_id)
        .first()
    )


def delete_analysis(db: Session, analysis: Analysis) -> None:
    db.delete(analysis)
    db.commit()

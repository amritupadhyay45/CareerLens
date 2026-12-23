import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.common import owned_analysis, translate_llm_errors
from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.optimized_resume import OptimizedResume
from app.models.user import User
from app.schemas.optimizer import OptimizedRead, OptimizedSave, PdfRequest
from app.services import optimizer_service
from app.services.pdf_export import render_pdf

router = APIRouter(prefix="/analyses/{analysis_id}/optimized", tags=["optimizer"])


def _existing(db: Session, analysis_id: uuid.UUID) -> OptimizedResume:
    row = optimizer_service.get_optimized(db, analysis_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="No optimized resume yet"
        )
    return row


@router.get("", response_model=OptimizedRead)
def get_optimized(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OptimizedResume:
    owned_analysis(db, analysis_id, current_user)
    return _existing(db, analysis_id)


@router.post("", response_model=OptimizedRead)
def generate_optimized(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OptimizedResume:
    analysis = owned_analysis(db, analysis_id, current_user)
    try:
        with translate_llm_errors():
            return optimizer_service.generate(db, analysis=analysis, user_id=current_user.id)
    except optimizer_service.OptimizeRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You have generated several resumes recently. Please wait a while.",
        ) from exc


@router.put("", response_model=OptimizedRead)
def save_optimized(
    analysis_id: uuid.UUID,
    payload: OptimizedSave,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OptimizedResume:
    owned_analysis(db, analysis_id, current_user)
    row = _existing(db, analysis_id)
    return optimizer_service.save_edits(
        db, row, payload.content.model_dump(), payload.template
    )


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_optimized(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    owned_analysis(db, analysis_id, current_user)
    optimizer_service.delete(db, _existing(db, analysis_id))


@router.post("/pdf")
def download_pdf(
    analysis_id: uuid.UUID,
    payload: PdfRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    owned_analysis(db, analysis_id, current_user)
    pdf = render_pdf(payload.content.model_dump(), payload.template)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="resume-optimized.pdf"'},
    )

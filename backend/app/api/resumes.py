import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core import rate_limit
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.quality import QualityReport
from app.schemas.resume import ResumeRead, ResumeSummary
from app.services import resume_service
from app.services.embedding_service import chunk_text, embed_texts
from app.services.pdf_parser import PdfExtractionError, extract_text_from_pdf
from app.services.resume_quality import build_quality_report
from app.services.skill_extractor import parse_resume_text

router = APIRouter(prefix="/resumes", tags=["resumes"])

PDF_MAGIC_BYTES = b"%PDF-"


def _process_resume(file_bytes: bytes) -> tuple[str, dict, list[tuple[str, list[float]]]]:
    text = extract_text_from_pdf(file_bytes)
    parsed_data = parse_resume_text(text)
    chunk_texts = chunk_text(text)
    chunks = list(zip(chunk_texts, embed_texts(chunk_texts), strict=True))
    return text, parsed_data, chunks


@router.post(
    "/upload", response_model=ResumeRead, status_code=status.HTTP_201_CREATED
)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeRead:
    rate_limit.enforce(
        "upload", str(current_user.id), settings.upload_per_user_per_hour, rate_limit.HOUR
    )
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF files are supported",
        )

    # Read one byte past the limit so we can detect oversized files
    # without ever loading the whole file into memory.
    file_bytes = await file.read(settings.max_upload_size_bytes + 1)
    if len(file_bytes) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the 5 MB limit",
        )
    if not file_bytes.startswith(PDF_MAGIC_BYTES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file does not look like a real PDF",
        )

    try:
        extracted_text, parsed_data, chunks = await run_in_threadpool(
            _process_resume, file_bytes
        )
    except PdfExtractionError as exc:
        raise HTTPException(
            status_code=422, detail=str(exc)
        ) from exc

    stored_path = resume_service.save_resume_file(current_user.id, file_bytes)

    resume = resume_service.create_resume(
        db,
        user_id=current_user.id,
        original_filename=file.filename or "resume.pdf",
        stored_path=stored_path,
        file_size_bytes=len(file_bytes),
        extracted_text=extracted_text,
        parsed_data=parsed_data,
        chunks=chunks,
    )
    return ResumeRead.model_validate(resume)


@router.get("", response_model=list[ResumeSummary])
def list_resumes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ResumeSummary]:
    resumes = resume_service.list_resumes_for_user(db, current_user.id)
    return [ResumeSummary.model_validate(r) for r in resumes]


@router.get("/{resume_id}/quality", response_model=QualityReport)
def get_resume_quality(
    resume_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    resume = resume_service.get_resume_for_user(db, resume_id, current_user.id)
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return build_quality_report(resume.extracted_text, resume.parsed_data)


@router.get("/{resume_id}", response_model=ResumeRead)
def get_resume(
    resume_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeRead:
    resume = resume_service.get_resume_for_user(db, resume_id, current_user.id)
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return ResumeRead.model_validate(resume)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    resume = resume_service.get_resume_for_user(db, resume_id, current_user.id)
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    resume_service.delete_resume(db, resume)

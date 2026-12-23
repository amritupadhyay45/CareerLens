import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.resume import Resume
from app.models.resume_chunk import ResumeChunk


def save_resume_file(user_id: uuid.UUID, file_bytes: bytes) -> str:
    user_dir = Path(settings.upload_dir) / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    # Server-generated filename: never trust the client's filename for paths.
    stored_path = user_dir / f"{uuid.uuid4()}.pdf"
    stored_path.write_bytes(file_bytes)
    return str(stored_path)


def create_resume(
    db: Session,
    *,
    user_id: uuid.UUID,
    original_filename: str,
    stored_path: str,
    file_size_bytes: int,
    extracted_text: str,
    parsed_data: dict,
    chunks: list[tuple[str, list[float]]],
) -> Resume:
    resume = Resume(
        user_id=user_id,
        original_filename=original_filename,
        stored_path=stored_path,
        file_size_bytes=file_size_bytes,
        extracted_text=extracted_text,
        parsed_data=parsed_data,
        chunks=[
            ResumeChunk(chunk_index=index, text=text, embedding=embedding)
            for index, (text, embedding) in enumerate(chunks)
        ],
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


def list_resumes_for_user(db: Session, user_id: uuid.UUID) -> list[Resume]:
    return (
        db.query(Resume)
        .filter(Resume.user_id == user_id)
        .order_by(Resume.created_at.desc())
        .all()
    )


def get_resume_for_user(
    db: Session, resume_id: uuid.UUID, user_id: uuid.UUID
) -> Resume | None:
    return (
        db.query(Resume)
        .filter(Resume.id == resume_id, Resume.user_id == user_id)
        .first()
    )


def delete_resume(db: Session, resume: Resume) -> None:
    Path(resume.stored_path).unlink(missing_ok=True)
    db.delete(resume)
    db.commit()

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.analysis import Analysis
from app.models.chat_message import ChatMessage
from app.models.resume import Resume
from app.services import llm_service

RATE_WINDOW = timedelta(hours=1)


class ChatRateLimitError(Exception):
    """The user sent too many chat messages recently."""


def list_messages(db: Session, analysis_id: uuid.UUID) -> list[ChatMessage]:
    return (
        db.query(ChatMessage)
        .filter(ChatMessage.analysis_id == analysis_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )


def _recent_history(db: Session, analysis_id: uuid.UUID) -> list[dict]:
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.analysis_id == analysis_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(settings.chat_history_messages)
        .all()
    )
    history = [{"role": row.role, "content": row.content} for row in reversed(rows)]
    while history and history[0]["role"] != "user":
        history.pop(0)
    return history


def _check_rate_limit(db: Session, user_id: uuid.UUID) -> None:
    since = datetime.now(timezone.utc) - RATE_WINDOW
    sent = (
        db.query(func.count(ChatMessage.id))
        .filter(
            ChatMessage.user_id == user_id,
            ChatMessage.role == "user",
            ChatMessage.created_at >= since,
        )
        .scalar()
    )
    if sent >= settings.chat_max_messages_per_hour:
        raise ChatRateLimitError


def send_message(
    db: Session, *, analysis: Analysis, user_id: uuid.UUID, message: str
) -> list[ChatMessage]:
    """Answer one message. Nothing is stored unless the model answers."""
    _check_rate_limit(db, user_id)
    resume = db.get(Resume, analysis.resume_id)

    result = llm_service.generate_chat_reply(
        resume_text=resume.extracted_text,
        job_title=analysis.job_title,
        job_description=analysis.job_description,
        analysis=analysis.breakdown,
        history=_recent_history(db, analysis.id),
        message=message,
    )

    asked_at = datetime.now(timezone.utc)
    user_message = ChatMessage(
        analysis_id=analysis.id, user_id=user_id, role="user", content=message, created_at=asked_at
    )
    reply = ChatMessage(
        analysis_id=analysis.id,
        user_id=user_id,
        role="assistant",
        content=result["reply"],
        created_at=asked_at + timedelta(milliseconds=1),
    )
    db.add_all([user_message, reply])
    db.commit()
    db.refresh(user_message)
    db.refresh(reply)
    return [user_message, reply]


def clear_messages(db: Session, analysis_id: uuid.UUID) -> None:
    db.query(ChatMessage).filter(ChatMessage.analysis_id == analysis_id).delete()
    db.commit()

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.analysis import Analysis
from app.models.user import User
from app.services import analysis_service, llm_service


@contextmanager
def translate_llm_errors() -> Iterator[None]:
    """Turn provider failures into clear HTTP errors without leaking details."""
    try:
        yield
    except llm_service.LLMNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI features are not configured on this server",
        ) from exc
    except llm_service.LLMUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI provider is temporarily unavailable. Please try again shortly.",
        ) from exc
    except llm_service.LLMResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI provider returned an unusable response. Please try again.",
        ) from exc


def owned_analysis(db: Session, analysis_id: uuid.UUID, user: User) -> Analysis:
    analysis = analysis_service.get_analysis_for_user(db, analysis_id, user.id)
    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    return analysis

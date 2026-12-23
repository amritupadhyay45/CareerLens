import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.analysis import Analysis
from app.models.user import User
from app.schemas.chat import ChatMessageRead, ChatSend, ChatThread
from app.schemas.analysis import AnalysisCreate, AnalysisRead, AnalysisSummary
from app.services import analysis_service, chat_service, llm_service, resume_service

router = APIRouter(prefix="/analyses", tags=["analyses"])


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


def _owned_analysis(db: Session, analysis_id: uuid.UUID, user: User) -> Analysis:
    analysis = analysis_service.get_analysis_for_user(db, analysis_id, user.id)
    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    return analysis


@router.post("", response_model=AnalysisRead, status_code=status.HTTP_201_CREATED)
def create_analysis(
    payload: AnalysisCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnalysisRead:
    resume = resume_service.get_resume_for_user(db, payload.resume_id, current_user.id)
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    analysis = analysis_service.create_analysis(
        db,
        resume=resume,
        job_title=payload.job_title,
        job_description=payload.job_description,
    )
    return AnalysisRead.model_validate(analysis)


@router.get("", response_model=list[AnalysisSummary])
def list_analyses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AnalysisSummary]:
    analyses = analysis_service.list_analyses_for_user(db, current_user.id)
    return [AnalysisSummary.model_validate(a) for a in analyses]


@router.get("/{analysis_id}", response_model=AnalysisRead)
def get_analysis(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnalysisRead:
    analysis = analysis_service.get_analysis_for_user(db, analysis_id, current_user.id)
    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    return AnalysisRead.model_validate(analysis)


@router.post("/{analysis_id}/rerun", response_model=AnalysisRead)
def rerun_analysis(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnalysisRead:
    analysis = analysis_service.get_analysis_for_user(db, analysis_id, current_user.id)
    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    return AnalysisRead.model_validate(analysis_service.rerun_analysis(db, analysis))


@router.post("/{analysis_id}/recommendations", response_model=AnalysisRead)
def generate_recommendations(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnalysisRead:
    analysis = _owned_analysis(db, analysis_id, current_user)
    with translate_llm_errors():
        analysis = analysis_service.generate_recommendations_for(db, analysis)
    return AnalysisRead.model_validate(analysis)


@router.get("/{analysis_id}/chat", response_model=ChatThread)
def get_chat(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatThread:
    _owned_analysis(db, analysis_id, current_user)
    messages = chat_service.list_messages(db, analysis_id)
    return ChatThread(messages=[ChatMessageRead.model_validate(m) for m in messages])


@router.post("/{analysis_id}/chat", response_model=ChatThread)
def send_chat_message(
    analysis_id: uuid.UUID,
    payload: ChatSend,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatThread:
    analysis = _owned_analysis(db, analysis_id, current_user)
    try:
        with translate_llm_errors():
            created = chat_service.send_message(
                db, analysis=analysis, user_id=current_user.id, message=payload.message
            )
    except chat_service.ChatRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You have sent a lot of messages. Please wait a while before asking more.",
        ) from exc
    return ChatThread(messages=[ChatMessageRead.model_validate(m) for m in created])


@router.delete("/{analysis_id}/chat", status_code=status.HTTP_204_NO_CONTENT)
def clear_chat(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    _owned_analysis(db, analysis_id, current_user)
    chat_service.clear_messages(db, analysis_id)


@router.delete("/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    analysis = analysis_service.get_analysis_for_user(db, analysis_id, current_user.id)
    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    analysis_service.delete_analysis(db, analysis)

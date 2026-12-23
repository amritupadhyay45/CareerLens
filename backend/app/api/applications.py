import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.common import owned_analysis
from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.application import Application
from app.models.user import User
from app.schemas.application import ApplicationCreate, ApplicationRead, ApplicationUpdate, Status
from app.services import application_service

router = APIRouter(prefix="/applications", tags=["applications"])


def _existing(db: Session, application_id: uuid.UUID, user: User) -> Application:
    application = application_service.get_for_user(db, application_id, user.id)
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return application


@router.get("", response_model=list[ApplicationRead])
def list_applications(
    status_filter: Status | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Application]:
    return application_service.list_for_user(db, current_user.id, status_filter)


@router.post("", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Application:
    if payload.analysis_id is not None:
        owned_analysis(db, payload.analysis_id, current_user)
    try:
        return application_service.create(db, user_id=current_user.id, data=payload.model_dump())
    except application_service.ApplicationLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have reached the maximum number of tracked applications.",
        ) from exc


@router.get("/{application_id}", response_model=ApplicationRead)
def get_application(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Application:
    return _existing(db, application_id, current_user)


@router.patch("/{application_id}", response_model=ApplicationRead)
def update_application(
    application_id: uuid.UUID,
    payload: ApplicationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Application:
    application = _existing(db, application_id, current_user)
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("analysis_id") is not None:
        owned_analysis(db, changes["analysis_id"], current_user)
    return application_service.update(db, application, changes)


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    application_service.delete(db, _existing(db, application_id, current_user))

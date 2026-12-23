import uuid
from datetime import date, datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.application import Application
from app.schemas.application import STATUSES


class ApplicationLimitError(Exception):
    """The user already has the maximum number of tracked applications."""


def list_for_user(db: Session, user_id: uuid.UUID, status: str | None = None) -> list[Application]:
    query = db.query(Application).filter(Application.user_id == user_id)
    if status is not None:
        query = query.filter(Application.status == status)
    return query.order_by(Application.updated_at.desc(), Application.created_at.desc()).all()


def get_for_user(db: Session, application_id: uuid.UUID, user_id: uuid.UUID) -> Application | None:
    return (
        db.query(Application)
        .filter(Application.id == application_id, Application.user_id == user_id)
        .first()
    )


def create(db: Session, *, user_id: uuid.UUID, data: dict) -> Application:
    total = db.query(func.count(Application.id)).filter(Application.user_id == user_id).scalar()
    if total >= settings.max_applications_per_user:
        raise ApplicationLimitError

    application = Application(user_id=user_id, **data)
    if application.status == "applied" and application.applied_on is None:
        application.applied_on = date.today()
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


def update(db: Session, application: Application, changes: dict) -> Application:
    previous_status = application.status
    new_status = changes.get("status")
    for field, value in changes.items():
        setattr(application, field, value)

    if new_status is not None and new_status != previous_status:
        application.status_changed_at = datetime.now(timezone.utc)
        if new_status == "applied" and application.applied_on is None:
            application.applied_on = date.today()

    db.commit()
    db.refresh(application)
    return application


def delete(db: Session, application: Application) -> None:
    db.delete(application)
    db.commit()


def counts_by_status(db: Session, user_id: uuid.UUID) -> dict[str, int]:
    rows = (
        db.query(Application.status, func.count(Application.id))
        .filter(Application.user_id == user_id)
        .group_by(Application.status)
        .all()
    )
    counts = {status: 0 for status in STATUSES}
    counts.update({status: count for status, count in rows})
    return counts

import shutil
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import dummy_hash, hash_password, verify_password
from app.models.user import User
from app.schemas.user import UserCreate


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(func.lower(User.email) == email.strip().lower()).first()


def create_user(db: Session, user_in: UserCreate) -> User:
    user = User(
        email=user_in.email.strip().lower(),
        hashed_password=hash_password(user_in.password),
        full_name=user_in.full_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if user is None:
        verify_password(password, dummy_hash())  # same cost as a real check, so timing leaks nothing
        return None
    return user if verify_password(password, user.hashed_password) else None


def delete_user(db: Session, user: User) -> None:
    """Delete the account; the database cascades to resumes, analyses, chats, applications
    and optimized resumes. The stored PDFs are removed afterwards."""
    upload_dir = Path(settings.upload_dir) / str(user.id)
    db.delete(user)
    db.commit()
    shutil.rmtree(upload_dir, ignore_errors=True)

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core import rate_limit
from app.core.config import settings
from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import AccountDelete, Token, UserCreate, UserRead
from app.services.user_service import (
    authenticate_user,
    create_user,
    delete_user,
    get_user_by_email,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(request: Request, user_in: UserCreate, db: Session = Depends(get_db)) -> User:
    rate_limit.enforce(
        "register", rate_limit.client_ip(request), settings.register_per_ip_per_hour, rate_limit.HOUR
    )
    if get_user_by_email(db, user_in.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )
    return create_user(db, user_in)


@router.post("/login", response_model=Token)
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Token:
    ip = rate_limit.client_ip(request)
    email = rate_limit.normalize_email(form_data.username)
    rate_limit.check_login_allowed(ip, email)

    user = authenticate_user(db, email, form_data.password)
    if user is None:
        rate_limit.record_login_failure(ip, email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    rate_limit.clear_login_failures(ip, email)
    return Token(access_token=create_access_token(subject=str(user.id)))


@router.get("/me", response_model=UserRead)
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    request: Request,
    payload: AccountDelete,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Permanently delete the account and everything it owns. Requires the password,
    and wrong guesses count like failed logins."""
    ip = rate_limit.client_ip(request)
    email = rate_limit.normalize_email(current_user.email)
    rate_limit.check_login_allowed(ip, email)
    if not verify_password(payload.password, current_user.hashed_password):
        rate_limit.record_login_failure(ip, email)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Incorrect password")

    delete_user(db, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

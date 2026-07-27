"""Authentication endpoints: register, login, guest, and current-user lookup.

These replace the frontend's mock localStorage-based auth in src/App.tsx /
src/pages/Login.tsx once the frontend is updated to call this API.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.token import Token
from app.schemas.user import UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _to_user_out(user: User) -> UserOut:
    return UserOut(id=user.id, name=user.name, email=user.email, isGuest=user.is_guest)


def _issue_token(user: User) -> Token:
    access_token = create_access_token(subject=str(user.id))
    return Token(access_token=access_token, user=_to_user_out(user))


@router.post("/register", response_model=Token)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> Token:
    normalized_email = payload.email.strip().lower()

    existing_user = db.query(User).filter(User.email == normalized_email).first()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        is_guest=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return _issue_token(user)


@router.post("/login", response_model=Token)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> Token:
    normalized_email = payload.email.strip().lower()

    user = db.query(User).filter(User.email == normalized_email).first()

    invalid_credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect email or password.",
    )

    if user is None or user.hashed_password is None:
        raise invalid_credentials

    if not verify_password(payload.password, user.hashed_password):
        raise invalid_credentials

    return _issue_token(user)


@router.post("/guest", response_model=Token)
def continue_as_guest(db: Session = Depends(get_db)) -> Token:
    """Create an ephemeral guest user so guests can still have search
    history and ratings tracked, matching the frontend's "Continue as
    Guest" button."""
    guest_email = f"guest-{uuid.uuid4().hex[:12]}@fridgefind.local"

    user = User(
        name="Guest",
        email=guest_email,
        hashed_password=None,
        is_guest=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return _issue_token(user)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return _to_user_out(current_user)

"""Current-user profile endpoints (e.g. for a future "Settings" screen)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import UserOut, UserUpdate

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        isGuest=current_user.is_guest,
    )


@router.patch("/me", response_model=UserOut)
def update_current_user(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    if payload.name is not None and payload.name.strip():
        current_user.name = payload.name.strip()
        db.add(current_user)
        db.commit()
        db.refresh(current_user)

    return UserOut(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        isGuest=current_user.is_guest,
    )

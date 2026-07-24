from pydantic import BaseModel, ConfigDict, EmailStr


class UserOut(BaseModel):
    """Matches the frontend's `AuthUser` type (src/types/auth.ts)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    isGuest: bool


class UserUpdate(BaseModel):
    name: str | None = None

"""Online user-study records.

Study responses are deliberately separate from recipe ratings: these rows
evaluate the final hybrid system, while ``ratings`` are interactions used by
future offline retraining.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class StudySession(Base):
    __tablename__ = "study_sessions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ingredients: Mapped[list] = mapped_column(JSON, nullable=False)
    selected_diet: Mapped[str] = mapped_column(String(32), nullable=False)
    recommended_recipe_ids: Mapped[list] = mapped_column(JSON, nullable=False)
    model_version: Mapped[str] = mapped_column(String(255), nullable=False)
    response_time_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    consent_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    user = relationship("User", back_populates="study_sessions")
    response = relationship(
        "StudyResponse",
        back_populates="session",
        cascade="all, delete-orphan",
        uselist=False,
    )


class StudyResponse(Base):
    __tablename__ = "study_responses"
    __table_args__ = (
        UniqueConstraint("session_id", name="uq_study_response_session"),
        UniqueConstraint("user_id", name="uq_study_response_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("study_sessions.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    selected_recipe_id: Mapped[int | None] = mapped_column(
        ForeignKey("recipes.id", ondelete="SET NULL"), nullable=True
    )
    selected_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    relevance: Mapped[int] = mapped_column(Integer, nullable=False)
    usefulness: Mapped[int] = mapped_column(Integer, nullable=False)
    acceptance: Mapped[int] = mapped_column(Integer, nullable=False)
    ease_of_use: Mapped[int] = mapped_column(Integer, nullable=False)
    satisfaction: Mapped[int] = mapped_column(Integer, nullable=False)
    optional_comment: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    session = relationship("StudySession", back_populates="response")
    user = relationship("User", back_populates="study_response")

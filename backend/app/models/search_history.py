"""Per-user search history, replacing the frontend's localStorage-based
history (see src/App.tsx readSearchHistory/writeSearchHistory)."""

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SearchHistory(Base):
    __tablename__ = "search_history"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    ingredients: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    selected_diet: Mapped[str] = mapped_column(String(32), nullable=False)
    recommended_recipe_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    searched_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    user = relationship("User", back_populates="search_history")

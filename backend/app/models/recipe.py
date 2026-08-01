"""Recipe model.

`ingredients` / `instructions` / `tags` are stored as JSON lists so we don't
need extra join tables for this project's scope. This table is a CACHE, not the
recommender's catalogue: rows are written by app/services/recommender.py as
recipes get recommended, so the detail and rating endpoints have something to
join against. The authoritative catalogue is artifacts/recipes.parquet.
"""

from sqlalchemy import JSON, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship


from app.db.base import Base


class Recipe(Base):
    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    image: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    calories: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cooking_time: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # List[str]
    ingredients: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    # List[str] - ordered cooking steps
    instructions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    # e.g. "Vegetarian" | "Vegan" | "Non-Vegetarian"
    diet: Mapped[str] = mapped_column(String(32), nullable=False, default="Vegetarian")
    # extra tags/categories used for filtering (e.g. "Gluten-Free", "High Protein")
    tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    # Cached aggregate rating fields (kept in sync when ratings change).
    average_rating: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rating_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    ratings = relationship("Rating", back_populates="recipe", cascade="all, delete-orphan")

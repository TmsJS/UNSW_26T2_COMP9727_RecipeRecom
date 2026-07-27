"""Import all models so Alembic can inspect the complete SQLAlchemy metadata."""

from app.models.user import User  # noqa: F401
from app.models.recipe import Recipe  # noqa: F401
from app.models.rating import Rating  # noqa: F401
from app.models.search_history import SearchHistory  # noqa: F401

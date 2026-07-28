"""Import all models before startup creates the SQLAlchemy schema."""

from app.models.user import User  # noqa: F401
from app.models.recipe import Recipe  # noqa: F401
from app.models.rating import Rating  # noqa: F401
from app.models.search_history import SearchHistory  # noqa: F401
from app.models.user_study import StudyResponse, StudySession  # noqa: F401

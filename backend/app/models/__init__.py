"""Import all models here so `Base.metadata` is aware of every table
before `create_all()` is called in db/seed.py or on app startup."""

from app.models.user import User  # noqa: F401
from app.models.recipe import Recipe  # noqa: F401
from app.models.rating import Rating  # noqa: F401
from app.models.search_history import SearchHistory  # noqa: F401

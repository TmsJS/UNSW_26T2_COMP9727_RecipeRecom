"""FastAPI application entrypoint.

Run from the `backend/` directory with:
    uvicorn app.main:app --reload

Then open http://127.0.0.1:8000/docs for the interactive API docs.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, history, ratings, recipes, user_study, users
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine
from recsys.engine import Recommender
from recsys.normalize import ensure_nltk

# Register every model on Base.metadata before create_all().
import app.models  # noqa: F401, E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    # SQLite is local and gitignored. A fresh checkout gets the authoritative
    # schema directly from the ORM models on first backend startup.
    Base.metadata.create_all(bind=engine)

    # The artifacts are hundreds of MB, so load them exactly once for the
    # lifetime of the API process rather than once per recommendation request.
    ensure_nltk()
    app.state.recommender = Recommender.load()

    try:
        yield
    finally:
        app.state.recommender = None


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(recipes.router)
app.include_router(ratings.router)
app.include_router(history.router)
app.include_router(user_study.router)


@app.get("/api/health", tags=["health"])
def health_check() -> dict:
    recommender = getattr(app.state, "recommender", None)
    return {
        "status": "ok" if recommender is not None else "loading",
        "model": recommender.meta if recommender is not None else None,
    }

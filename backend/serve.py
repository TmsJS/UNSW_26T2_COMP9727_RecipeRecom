#!/usr/bin/env python3
"""REFERENCE IMPLEMENTATION -- a minimal FastAPI wrapper around the model.

    uvicorn serve:app --reload --port 8000

This is NOT the project's backend and is not prescriptive. It exists to (a) prove
the model works over HTTP and (b) show the wiring. Whoever owns the service should
feel free to replace it entirely -- different framework, different routes,
different auth, real database.

The only parts worth copying:
  * load the Recommender ONCE at startup (see `lifespan`), never per request;
  * call `rec.recommend(ingredients, diet, user_id)` and return its dicts as-is.

Requires artifacts built by train.py. Interactive docs at /docs.
"""
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import List, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from recsys import config
from recsys.engine import Recommender
from recsys.normalize import ensure_nltk

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("serve")

STATE: dict = {}

Diet = Literal["all", "vegetarian", "vegan", "omnivore", "gluten-free"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Artifacts load ONCE at startup, not per request (they're ~hundreds of MB).
    ensure_nltk()
    log.info("loading artifacts from %s", config.ARTIFACT_DIR)
    STATE["rec"] = Recommender.load()
    log.info("ready: %s", STATE["rec"].meta)
    yield
    STATE.clear()


app = FastAPI(
    title="Ingredient-Based Recipe Recommender",
    version="1.0.0",
    lifespan=lifespan,
)

# TODO(backend): restrict to the actual frontend origin before deploying.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------ schemas
class RecommendRequest(BaseModel):
    ingredients: List[str] = Field(..., min_length=1, examples=[["egg", "flour", "milk"]])
    diet: Diet = "all"
    user_id: Optional[int] = Field(
        None, description="Omit for anonymous/new users -> content-only cold start."
    )
    top_n: int = Field(config.TOP_N, ge=1, le=20)


class Card(BaseModel):
    recipe_id: int
    name: str
    diet: Literal["Vegetarian", "Vegan", "Non-Vegetarian"] = Field(
        ..., description="Matches the frontend Recipe['diet'] union exactly."
    )
    match_pct: float = Field(..., description="Plain ingredient coverage, 0-100.")
    matched: List[str]
    missing: List[str]
    n_ingredients: int
    ingredients: List[str]
    calories: float
    minutes: int
    steps: List[str]
    score: float
    alpha: float = Field(..., description="Content weight actually used for this user.")


class RecommendResponse(BaseModel):
    count: int
    diet: Diet
    results: List[Card]


class FeedbackRequest(BaseModel):
    user_id: int
    recipe_id: int
    rating: Optional[int] = Field(None, ge=1, le=5, description="'Cooked this?' stars.")
    thumb: Optional[Literal["up", "down"]] = Field(
        None, description="Lightweight relevance signal on the shown ranking."
    )


# ---------------------------------------------------------------- endpoints
@app.get("/health")
def health():
    rec = STATE.get("rec")
    return {"status": "ok" if rec else "loading", "model": rec.meta if rec else None}


@app.get("/diets")
def diets():
    """Valid values for the dietary filter -- drive the frontend dropdown from this."""
    return {"diets": list(config.DIETS)}


@app.post("/recommend", response_model=RecommendResponse)
def recommend(req: RecommendRequest):
    rec: Recommender = STATE.get("rec")
    if rec is None:
        raise HTTPException(503, "Model not loaded yet")

    results = rec.recommend(
        ingredients=req.ingredients,
        diet=req.diet,
        user_id=req.user_id,
        top_n=req.top_n,
    )
    return {"count": len(results), "diet": req.diet, "results": results}


@app.post("/feedback", status_code=201)
def feedback(req: FeedbackRequest):
    """Append a rating / thumb. Consumed by the next train.py run.

    Append-only JSONL is deliberate: it's crash-safe, trivially inspectable, and
    swapping it for a real DB later only touches this function.

    NOTE: `user_id` shares a namespace with the Food.com dataset's user ids --
    train.py folds these events straight into that interactions table. Allocate
    app user ids that cannot collide (e.g. offset by 10_000_000_000), or a new
    app user inherits a Food.com user's rating history, alpha, and CF taste.

    NOTE: thumbs are currently write-only -- train.py folds in numeric ratings
    only. `thumb` events are stored for future use but don't affect the model yet.
    """
    if req.rating is None and req.thumb is None:
        raise HTTPException(400, "Provide at least one of `rating` or `thumb`")

    event = {
        "user_id": req.user_id,
        "recipe_id": req.recipe_id,
        "rating": req.rating,
        "thumb": req.thumb,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    config.FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(config.FEEDBACK_PATH, "a") as fh:
        fh.write(json.dumps(event) + "\n")
    return {"ok": True}

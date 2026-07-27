"""Integration tests for the recsys-to-application adapter."""

from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.deps import get_recommender
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.recipe import Recipe
from app.services.feedback import append_rating_feedback
from app.services.recommender import (
    MODEL_USER_ID_OFFSET,
    PLACEHOLDER_IMAGE,
    recommend,
    to_model_diet,
)
from recsys import config


SAMPLE_CARD: dict[str, Any] = {
    "recipe_id": 112374,
    "name": "bestemor s norwegian pancakes",
    "diet": "Vegetarian",
    "match_pct": 100.0,
    "matched": ["butter", "egg", "flour", "milk"],
    "missing": [],
    "n_ingredients": 4,
    "ingredients": ["butter", "egg", "flour", "milk"],
    "calories": 93.2,
    "minutes": 25,
    "steps": ["beat eggs", "add milk", "cook the pancakes"],
    "score": 1.0,
    "alpha": 1.0,
}


class FakeRecommender:
    meta = {"n_recipes": 1}

    def __init__(self, cards: list[dict[str, Any]] | None = None) -> None:
        self.cards = cards if cards is not None else [SAMPLE_CARD]
        self.calls: list[dict[str, Any]] = []

    def recommend(self, **kwargs: Any) -> list[dict[str, Any]]:
        self.calls.append(kwargs)
        return self.cards


@pytest.fixture
def db() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    local_session = sessionmaker(bind=engine)
    session = local_session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_adapter_maps_model_output_and_caches_recipe(db: Session) -> None:
    model = FakeRecommender()

    results = recommend(
        db=db,
        recommender=model,  # type: ignore[arg-type]
        ingredients=["egg", "flour"],
        diet="Vegetarian",
        top_n=5,
        user_id=42,
    )

    assert model.calls == [
        {
            "ingredients": ["egg", "flour"],
            "diet": "vegetarian",
            "user_id": MODEL_USER_ID_OFFSET + 42,
            "top_n": 5,
        }
    ]
    assert len(results) == 1
    assert results[0].id == SAMPLE_CARD["recipe_id"]
    assert results[0].image == PLACEHOLDER_IMAGE
    assert results[0].calories == pytest.approx(93.2)
    assert results[0].matchPercentage == 100

    cached = db.get(Recipe, SAMPLE_CARD["recipe_id"])
    assert cached is not None
    assert cached.name == SAMPLE_CARD["name"]
    assert cached.calories == pytest.approx(93.2)
    assert cached.instructions == SAMPLE_CARD["steps"]


def test_sync_preserves_existing_rating_aggregate(db: Session) -> None:
    recipe = Recipe(
        id=SAMPLE_CARD["recipe_id"],
        name="old name",
        image="old image",
        calories=1,
        cooking_time=1,
        ingredients=[],
        instructions=[],
        diet="Vegetarian",
        tags=[],
        average_rating=4.5,
        rating_count=2,
    )
    db.add(recipe)
    db.commit()

    recommend(
        db=db,
        recommender=FakeRecommender(),  # type: ignore[arg-type]
        ingredients=["egg"],
        diet="All Recipes",
    )

    db.refresh(recipe)
    assert recipe.name == SAMPLE_CARD["name"]
    assert recipe.average_rating == pytest.approx(4.5)
    assert recipe.rating_count == 2


def test_unknown_frontend_diet_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown diet"):
        to_model_diet("Keto")


def test_recommendation_api_and_detail_use_same_cached_recipe(db: Session) -> None:
    model = FakeRecommender()

    def override_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_recommender] = lambda: model
    try:
        client = TestClient(app)
        response = client.post(
            "/api/recipes/recommendations",
            json={
                "ingredients": ["egg", "flour", "milk", "butter"],
                "diet": "Vegetarian",
                "topN": 5,
            },
        )
        assert response.status_code == 200
        assert response.json()[0]["id"] == SAMPLE_CARD["recipe_id"]

        detail = client.get(f"/api/recipes/{SAMPLE_CARD['recipe_id']}")
        assert detail.status_code == 200
        assert detail.json()["name"] == SAMPLE_CARD["name"]
        assert detail.json()["averageRating"] == 0.0

        ratings = client.get(f"/api/recipes/{SAMPLE_CARD['recipe_id']}/ratings")
        assert ratings.status_code == 200
        assert ratings.json() == []
    finally:
        app.dependency_overrides.clear()


def test_rating_feedback_uses_isolated_model_user_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    feedback_path = tmp_path / "feedback.jsonl"
    monkeypatch.setattr(config, "FEEDBACK_PATH", feedback_path)

    append_rating_feedback(user_id=7, recipe_id=112374, rating=5)

    event = feedback_path.read_text().strip()
    assert f'"user_id": {MODEL_USER_ID_OFFSET + 7}' in event
    assert '"recipe_id": 112374' in event
    assert '"rating": 5' in event

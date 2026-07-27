"""Online user-study API tests."""

from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.deps import get_recommender
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user_study import StudyResponse, StudySession
from app.models.user import User


def make_card(recipe_id: int) -> dict[str, Any]:
    return {
        "recipe_id": recipe_id,
        "name": f"recipe {recipe_id}",
        "diet": "Vegetarian",
        "match_pct": 90.0,
        "matched": ["egg"],
        "missing": ["flour"],
        "n_ingredients": 2,
        "ingredients": ["egg", "flour"],
        "calories": 100.0,
        "minutes": 20,
        "steps": ["cook"],
        "score": 0.9,
        "alpha": 1.0,
    }


class FakeRecommender:
    meta = {"built_at": "2026-07-28T10:00:00+00:00"}

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def recommend(self, **kwargs: Any) -> list[dict[str, Any]]:
        self.calls.append(kwargs)
        return [make_card(recipe_id) for recipe_id in range(101, 106)]


@pytest.fixture
def study_client() -> Generator[tuple[TestClient, Session, FakeRecommender], None, None]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    local_session = sessionmaker(bind=test_engine)
    db = local_session()
    user = User(
        name="Study participant",
        email="participant@example.com",
        hashed_password=None,
        is_guest=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    recommender = FakeRecommender()

    def override_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_recommender] = lambda: recommender
    client = TestClient(app)
    client.headers["Authorization"] = (
        f"Bearer {create_access_token(subject=str(user.id))}"
    )
    try:
        yield client, db, recommender
    finally:
        app.dependency_overrides.clear()
        db.close()
        Base.metadata.drop_all(test_engine)
        test_engine.dispose()


def start_session(client: TestClient) -> str:
    response = client.post(
        "/api/study/recommendations",
        json={
            "ingredients": ["egg", "flour"],
            "diet": "Vegetarian",
            "consentAccepted": True,
            "consentVersion": "2026-07-28",
        },
    )
    assert response.status_code == 200
    return response.json()["sessionId"]


def valid_response(selected_recipe_id: int | None = 103) -> dict[str, Any]:
    return {
        "selectedRecipeId": selected_recipe_id,
        "relevance": 5,
        "usefulness": 4,
        "acceptance": 4,
        "easeOfUse": 5,
        "satisfaction": 4,
        "optionalComment": "Useful recommendations.",
    }


def test_study_records_exact_top_five_and_model_version(
    study_client: tuple[TestClient, Session, FakeRecommender],
) -> None:
    client, db, recommender = study_client
    session_id = start_session(client)

    assert recommender.calls[0]["top_n"] == 5
    study_session = db.get(StudySession, session_id)
    assert study_session is not None
    assert study_session.recommended_recipe_ids == [101, 102, 103, 104, 105]
    assert study_session.model_version == "2026-07-28T10:00:00+00:00"


def test_response_records_selection_rank_and_five_answers(
    study_client: tuple[TestClient, Session, FakeRecommender],
) -> None:
    client, db, _ = study_client
    session_id = start_session(client)

    response = client.post(
        f"/api/study/sessions/{session_id}/response",
        json=valid_response(),
    )

    assert response.status_code == 201
    assert response.json()["selectedRank"] == 3
    stored = db.query(StudyResponse).one()
    assert stored.relevance == 5
    assert stored.ease_of_use == 5
    assert client.get("/api/study/status").json() == {"completed": True}


def test_none_selection_is_recorded(
    study_client: tuple[TestClient, Session, FakeRecommender],
) -> None:
    client, db, _ = study_client
    session_id = start_session(client)

    response = client.post(
        f"/api/study/sessions/{session_id}/response",
        json=valid_response(selected_recipe_id=None),
    )

    assert response.status_code == 201
    assert response.json()["selectedRank"] is None
    assert db.query(StudyResponse).one().selected_recipe_id is None


def test_recipe_outside_top_five_is_rejected(
    study_client: tuple[TestClient, Session, FakeRecommender],
) -> None:
    client, _, _ = study_client
    session_id = start_session(client)

    response = client.post(
        f"/api/study/sessions/{session_id}/response",
        json=valid_response(selected_recipe_id=999),
    )

    assert response.status_code == 422


def test_user_cannot_submit_twice(
    study_client: tuple[TestClient, Session, FakeRecommender],
) -> None:
    client, _, _ = study_client
    first_session = start_session(client)
    assert (
        client.post(
            f"/api/study/sessions/{first_session}/response",
            json=valid_response(),
        ).status_code
        == 201
    )

    second_start = client.post(
        "/api/study/recommendations",
        json={
            "ingredients": ["tomato"],
            "diet": "All Recipes",
            "consentAccepted": True,
            "consentVersion": "2026-07-28",
        },
    )
    assert second_start.status_code == 409

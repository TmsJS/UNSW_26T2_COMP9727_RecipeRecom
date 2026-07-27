"""SQLite-to-JSONL feedback export tests."""

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.db.base import Base
from app.models.rating import Rating
from app.models.recipe import Recipe
from app.models.user import User
from app.services.feedback import export_rating_feedback
from app.services.recommender import MODEL_USER_ID_OFFSET


def _recipe(recipe_id: int) -> Recipe:
    return Recipe(
        id=recipe_id,
        name=f"recipe {recipe_id}",
        image="",
        calories=100,
        cooking_time=20,
        ingredients=["egg"],
        instructions=["cook"],
        diet="Vegetarian",
        tags=[],
    )


def test_export_replaces_stale_events_with_latest_database_rows(
    tmp_path: Path,
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'app.db'}")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        user = User(
            name="Participant",
            email="participant@example.com",
            hashed_password=None,
            is_guest=True,
        )
        recipe_one = _recipe(101)
        recipe_two = _recipe(202)
        db.add_all([user, recipe_one, recipe_two])
        db.commit()
        db.refresh(user)

        first_rating = Rating(
            user_id=user.id,
            recipe_id=recipe_one.id,
            rating=3,
            created_at=datetime(2026, 7, 28, 1, 2, 3, tzinfo=timezone.utc),
        )
        second_rating = Rating(
            user_id=user.id,
            recipe_id=recipe_two.id,
            rating=4,
            created_at=datetime(2026, 7, 28, 2, 3, 4, tzinfo=timezone.utc),
        )
        db.add_all([first_rating, second_rating])
        db.commit()

        # Re-rating updates the authoritative row rather than adding an event.
        first_rating.rating = 5
        db.commit()

        output = tmp_path / "feedback.jsonl"
        output.write_text('{"stale": true}\n', encoding="utf-8")

        assert export_rating_feedback(db, output) == 2

    events = [
        json.loads(line)
        for line in output.read_text(encoding="utf-8").splitlines()
    ]
    assert events == [
        {
            "date": "2026-07-28",
            "rating": 5,
            "recipe_id": 101,
            "thumb": None,
            "ts": "2026-07-28T01:02:03+00:00",
            "user_id": MODEL_USER_ID_OFFSET + 1,
        },
        {
            "date": "2026-07-28",
            "rating": 4,
            "recipe_id": 202,
            "thumb": None,
            "ts": "2026-07-28T02:03:04+00:00",
            "user_id": MODEL_USER_ID_OFFSET + 1,
        },
    ]

    engine.dispose()


def test_export_with_no_ratings_writes_an_empty_snapshot(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'empty.db'}")
    Base.metadata.create_all(engine)
    output = tmp_path / "feedback.jsonl"
    output.write_text('{"old": "event"}\n', encoding="utf-8")

    with Session(engine) as db:
        assert export_rating_feedback(db, output) == 0

    assert output.read_text(encoding="utf-8") == ""
    engine.dispose()

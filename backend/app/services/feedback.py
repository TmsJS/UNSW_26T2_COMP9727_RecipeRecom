"""Persist and export in-app ratings for the next offline retrain."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.rating import Rating
from app.services.recommender import to_model_user_id
from recsys import config


def _as_utc(value: datetime) -> datetime:
    """Normalise SQLite's possibly-naive timestamps for stable JSON output."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _rating_event(rating: Rating) -> dict[str, object]:
    created_at = _as_utc(rating.created_at)
    return {
        "user_id": to_model_user_id(rating.user_id),
        "recipe_id": rating.recipe_id,
        "rating": rating.rating,
        "thumb": None,
        "date": created_at.strftime("%Y-%m-%d"),
        "ts": created_at.isoformat(),
    }


def append_rating_feedback(user_id: int, recipe_id: int, rating: int) -> None:
    """Append one numeric rating using the model-safe user ID namespace."""
    now = datetime.now(timezone.utc)
    event = {
        "user_id": to_model_user_id(user_id),
        "recipe_id": recipe_id,
        "rating": rating,
        "thumb": None,
        "date": now.strftime("%Y-%m-%d"),
        "ts": now.isoformat(),
    }
    config.FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(config.FEEDBACK_PATH, "a", encoding="utf-8") as feedback_file:
        feedback_file.write(json.dumps(event) + "\n")


def export_rating_feedback(
    db: Session,
    output_path: Path | None = None,
) -> int:
    """Atomically replace JSONL with the latest SQLite rating snapshot.

    ``ratings`` has a unique constraint on (user_id, recipe_id), so exporting
    the table removes duplicate/stale append-only events while retaining the
    exact JSON shape consumed by ``train.py``.
    """
    destination = Path(output_path or config.FEEDBACK_PATH)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f".{destination.name}.tmp")

    ratings = (
        db.query(Rating)
        .order_by(Rating.user_id, Rating.recipe_id)
        .all()
    )

    try:
        with temporary.open("w", encoding="utf-8") as feedback_file:
            for rating in ratings:
                feedback_file.write(
                    json.dumps(_rating_event(rating), sort_keys=True) + "\n"
                )
            feedback_file.flush()
            os.fsync(feedback_file.fileno())
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)

    return len(ratings)

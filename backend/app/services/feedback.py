"""Persist in-app ratings for the next offline recommender retrain."""

import json
from datetime import datetime, timezone

from app.services.recommender import to_model_user_id
from recsys import config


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

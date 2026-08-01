"""Synthetic persona demonstration package.

Everything under `demo/` exists to show that the implemented pipeline
(rate -> export -> retrain -> personalized ranking) actually works end to end.
The personas are fabricated. Their ratings are not real users, not user-study
responses, and not evidence that personalization improves anyone's experience.

The guards below are the reason this package is safe to hand to a teammate: no
demo tool touches a database or feedback file unless the operator has explicitly
opted in AND both paths are visibly demo paths.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from pydantic import ValidationError

from app.schemas.auth import LoginRequest

DEMO_FLAG = "ALLOW_SYNTHETIC_DEMO_DATA"

# Fixed high local IDs keep the demo reproducible: it never depends on whatever
# autoincrement IDs happen to exist in a given developer's database.
RESERVED_LOCAL_ID_MIN = 910_000

PERSONAS_PATH = Path(__file__).resolve().parent / "personas.json"

DEMO_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "demo-output"


class DemoSafetyError(RuntimeError):
    """Raised when a demo tool would write outside the isolated demo paths."""


def require_demo_flag() -> None:
    value = os.getenv(DEMO_FLAG)
    if value != "1":
        raise DemoSafetyError(
            f"{DEMO_FLAG} must be set to exactly '1' to run a synthetic demo "
            f"tool (got {value!r}). This flag exists so fabricated ratings are "
            "never written by accident."
        )


def require_demo_database(database_url: str) -> None:
    if "demo" not in database_url.lower():
        raise DemoSafetyError(
            f"refusing to write synthetic data to {database_url!r}: the database "
            "URL must contain 'demo'. Set DATABASE_URL=sqlite:///./fridgefind-demo.db"
        )


def require_demo_feedback_path(feedback_path: Path) -> None:
    if "demo" not in str(feedback_path).lower():
        raise DemoSafetyError(
            f"refusing to write synthetic feedback to {feedback_path}: the path "
            "must contain 'demo'. Set RECSYS_FEEDBACK_PATH=./demo-data/feedback.jsonl"
        )


def load_personas(path: Path | None = None) -> dict:
    """Read and structurally validate personas.json.

    Validation is deliberately strict and happens before any write, so a typo in
    the configuration fails the whole run rather than half-seeding a database.
    """
    source = Path(path or PERSONAS_PATH)
    with source.open(encoding="utf-8") as fh:
        document = json.load(fh)

    if document.get("schemaVersion") != 1:
        raise ValueError(f"{source}: unsupported schemaVersion")
    if not document.get("disclosure"):
        raise ValueError(f"{source}: a synthetic-data disclosure is required")

    personas = document.get("personas") or []
    if len(personas) < 2:
        raise ValueError(f"{source}: at least two personas are required")

    seen_ids: set[int] = set()
    seen_emails: set[str] = set()
    for persona in personas:
        local_id = persona.get("localUserId")
        if not isinstance(local_id, int) or local_id < RESERVED_LOCAL_ID_MIN:
            raise ValueError(
                f"{source}: localUserId {local_id!r} is outside the reserved "
                f"demo range (>= {RESERVED_LOCAL_ID_MIN})"
            )
        if local_id in seen_ids:
            raise ValueError(f"{source}: duplicate localUserId {local_id}")
        seen_ids.add(local_id)

        for field in ("name", "email", "password", "description"):
            if not persona.get(field):
                raise ValueError(f"{source}: persona {local_id} is missing {field}")

        # Structural checks alone are not enough: these credentials are used
        # through the real login endpoint during the presentation. Validate
        # them with that endpoint's schema now, before the seeder writes
        # anything. In particular, EmailStr rejects special-use TLDs such as
        # ``.invalid`` even though they look like plausible demo addresses.
        try:
            credentials = LoginRequest(
                email=persona["email"], password=persona["password"]
            )
        except ValidationError as exc:
            messages = "; ".join(error["msg"] for error in exc.errors())
            raise ValueError(
                f"{source}: persona {local_id} has login-incompatible "
                f"credentials: {messages}"
            ) from exc

        # Store exactly the same normalised value that /register and /login use.
        # This keeps mixed-case input authenticatable on case-sensitive SQLite.
        normalized_email = str(credentials.email).strip().lower()
        if normalized_email in seen_emails:
            raise ValueError(
                f"{source}: duplicate persona email {normalized_email!r}"
            )
        seen_emails.add(normalized_email)
        persona["email"] = normalized_email

        ratings = persona.get("ratings") or []
        if len(ratings) < 20:
            raise ValueError(
                f"{source}: persona {local_id} has {len(ratings)} ratings, "
                "at least 20 are required"
            )

        rated: set[int] = set()
        for entry in ratings:
            recipe_id, value = entry.get("recipeId"), entry.get("rating")
            if not isinstance(recipe_id, int):
                raise ValueError(f"{source}: persona {local_id} has a non-integer recipeId")
            if recipe_id in rated:
                raise ValueError(
                    f"{source}: persona {local_id} rates recipe {recipe_id} twice"
                )
            rated.add(recipe_id)
            if not isinstance(value, int) or not 1 <= value <= 5:
                raise ValueError(
                    f"{source}: persona {local_id} recipe {recipe_id} has an "
                    f"out-of-range rating {value!r}"
                )
            if not entry.get("rationale"):
                raise ValueError(
                    f"{source}: persona {local_id} recipe {recipe_id} needs a rationale"
                )

        if not any(entry["rating"] >= 4 for entry in ratings):
            raise ValueError(f"{source}: persona {local_id} has no positive ratings")
        if not any(entry["rating"] <= 2 for entry in ratings):
            raise ValueError(f"{source}: persona {local_id} has no negative ratings")

    # Identical histories would make any ranking difference impossible to
    # attribute to personalization.
    histories = [
        frozenset((e["recipeId"], e["rating"]) for e in p["ratings"]) for p in personas
    ]
    if len(set(histories)) != len(histories):
        raise ValueError(f"{source}: two personas share an identical rating history")

    return document

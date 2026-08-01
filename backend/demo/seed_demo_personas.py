#!/usr/bin/env python3
"""Create the synthetic persona users, ratings and feedback snapshot.

Run from backend/:

    ALLOW_SYNTHETIC_DEMO_DATA=1 \\
    DATABASE_URL=sqlite:///./fridgefind-demo.db \\
    RECSYS_FEEDBACK_PATH=./demo-data/feedback.jsonl \\
    python -m demo.seed_demo_personas

The script is idempotent: running it twice produces the same users, the same
ratings and the same row counts. It never falls back to the real database or the
real feedback file -- if the environment is not isolated it exits non-zero.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401  (registers every mapper before create_all)
from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.models.rating import Rating
from app.models.recipe import Recipe
from app.models.user import User
from app.services.feedback import export_rating_feedback
from demo import (
    DemoSafetyError,
    load_personas,
    require_demo_database,
    require_demo_feedback_path,
    require_demo_flag,
)
from recsys import config

# recsys categories -> the casing the frontend's Recipe type expects.
DIET_LABEL = {
    "vegan": "Vegan",
    "vegetarian": "Vegetarian",
    "non-vegetarian": "Non-Vegetarian",
}


def load_catalogue(recipes_path: Path, recipe_ids: set[int]) -> dict[int, dict]:
    """Load metadata for the rated recipes, failing before any write.

    Ratings carry a foreign key to `recipes`, so every configured ID must exist
    in the serving artifact. Checking all of them up front means an unknown ID
    can never leave the database half-seeded.
    """
    if not recipes_path.exists():
        raise DemoSafetyError(
            f"recipe catalogue {recipes_path} not found. Train artifacts first, "
            "or pass --recipes with an explicit path."
        )

    catalogue = pd.read_parquet(recipes_path)
    catalogue = catalogue[catalogue["id"].astype(int).isin(recipe_ids)]

    found = {int(row["id"]): row for _, row in catalogue.iterrows()}
    missing = sorted(recipe_ids - set(found))
    if missing:
        raise DemoSafetyError(
            f"{len(missing)} configured recipe ID(s) are not in {recipes_path}: "
            f"{missing}. Fix personas.json before seeding."
        )

    return {
        recipe_id: {
            "name": str(row["name"]),
            "calories": float(row["calories"]),
            "minutes": int(row["minutes"]),
            "ingredients": list(row["ingredients"]),
            "steps": list(row["steps"]),
            "diet": DIET_LABEL.get(str(row["category"]), "Non-Vegetarian"),
        }
        for recipe_id, row in found.items()
    }


def _upsert_user(db: Session, persona: dict) -> User:
    user = db.get(User, persona["localUserId"])
    if user is None:
        user = User(id=persona["localUserId"])
    user.name = persona["name"]
    user.email = persona["email"]
    user.hashed_password = hash_password(persona["password"])
    user.is_guest = False
    db.add(user)
    return user


def _upsert_recipe(db: Session, recipe_id: int, meta: dict) -> Recipe:
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        recipe = Recipe(id=recipe_id)
    recipe.name = meta["name"]
    recipe.image = "/recipe-placeholder.svg"
    recipe.calories = meta["calories"]
    recipe.cooking_time = meta["minutes"]
    recipe.ingredients = meta["ingredients"]
    recipe.instructions = meta["steps"]
    recipe.diet = meta["diet"]
    recipe.tags = []
    db.add(recipe)
    return recipe


def _upsert_rating(db: Session, user_id: int, recipe_id: int, value: int) -> None:
    rating = (
        db.query(Rating)
        .filter(Rating.user_id == user_id, Rating.recipe_id == recipe_id)
        .one_or_none()
    )
    if rating is None:
        rating = Rating(user_id=user_id, recipe_id=recipe_id)
    rating.rating = value
    db.add(rating)


def _prune_unconfigured_ratings(db: Session, user_id: int, keep: set[int]) -> set[int]:
    """Drop ratings this persona no longer configures.

    Without this, editing personas.json leaves orphan ratings behind and the
    exported snapshot no longer matches the committed configuration. Scoped to
    one demo user, so it can never touch anybody else's rows.
    """
    stale = (
        db.query(Rating)
        .filter(Rating.user_id == user_id, Rating.recipe_id.notin_(keep))
        .all()
    )
    removed = {rating.recipe_id for rating in stale}
    for rating in stale:
        db.delete(rating)
    return removed


def _refresh_aggregates(db: Session, recipe_ids: set[int]) -> None:
    """Recompute the cached rating aggregates for the recipes we touched."""
    for recipe_id in recipe_ids:
        values = [
            r.rating
            for r in db.query(Rating).filter(Rating.recipe_id == recipe_id).all()
        ]
        recipe = db.get(Recipe, recipe_id)
        if recipe is None:
            continue
        recipe.rating_count = len(values)
        recipe.average_rating = round(sum(values) / len(values), 2) if values else 0.0


def _require_only_configured_rating_users(
    db: Session, configured_user_ids: set[int]
) -> None:
    """Refuse to export ratings belonging to any non-configured user.

    ``export_rating_feedback`` intentionally exports the complete ratings table.
    That is correct for the application, but a demo snapshot must contain only
    the committed synthetic histories. A stale persona ID, a guest rating or a
    manually-created account would otherwise be silently trained into the demo
    artifact and make the run irreproducible.
    """
    rated_user_ids = {
        int(user_id)
        for (user_id,) in db.query(Rating.user_id).distinct().all()
    }
    unexpected = sorted(rated_user_ids - configured_user_ids)
    if unexpected:
        raise DemoSafetyError(
            "refusing to export a mixed demo snapshot: ratings exist for "
            f"non-configured user ID(s) {unexpected}. Use a fresh isolated demo "
            "database or remove those rows after confirming they are disposable."
        )


def seed(db: Session, personas: list[dict], catalogue: dict[int, dict]) -> list[dict]:
    """Write personas, recipes and ratings. Caller owns the transaction."""
    summaries = []
    touched: set[int] = set()

    for persona in personas:
        user = _upsert_user(db, persona)
        db.flush()  # the ratings below need the user row to exist

        for entry in persona["ratings"]:
            recipe_id = entry["recipeId"]
            _upsert_recipe(db, recipe_id, catalogue[recipe_id])
            touched.add(recipe_id)
        db.flush()

        configured = {entry["recipeId"] for entry in persona["ratings"]}
        touched |= _prune_unconfigured_ratings(db, user.id, configured)
        for entry in persona["ratings"]:
            _upsert_rating(db, user.id, entry["recipeId"], entry["rating"])
        db.flush()

        summaries.append(
            {
                "local_user_id": user.id,
                "model_user_id": config.MODEL_USER_ID_OFFSET + user.id,
                "name": persona["name"],
                "email": persona["email"],
                "n_ratings": len(persona["ratings"]),
            }
        )

    _refresh_aggregates(db, touched)
    return summaries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--recipes",
        type=Path,
        default=None,
        help="recipe catalogue parquet (default: RECSYS_ARTIFACT_DIR/recipes.parquet)",
    )
    parser.add_argument(
        "--personas",
        type=Path,
        default=None,
        help="persona configuration (default: demo/personas.json)",
    )
    args = parser.parse_args(argv)

    try:
        require_demo_flag()
        require_demo_database(settings.database_url)
        require_demo_feedback_path(config.FEEDBACK_PATH)

        document = load_personas(args.personas)
        personas = document["personas"]
        recipe_ids = {
            entry["recipeId"] for p in personas for entry in p["ratings"]
        }
        recipes_path = args.recipes or (config.ARTIFACT_DIR / "recipes.parquet")
        catalogue = load_catalogue(recipes_path, recipe_ids)
    except (DemoSafetyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    engine = create_engine(
        settings.database_url,
        connect_args=(
            {"check_same_thread": False}
            if settings.database_url.startswith("sqlite")
            else {}
        ),
    )
    Base.metadata.create_all(engine)

    try:
        with sessionmaker(bind=engine)() as db:
            _require_only_configured_rating_users(
                db, {persona["localUserId"] for persona in personas}
            )
            summaries = seed(db, personas, catalogue)
            db.commit()
            # The authoritative exporter is reused so the demo snapshot is
            # byte-identical in shape to what the running application produces.
            n_events = export_rating_feedback(db)
    except DemoSafetyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()

    print(document["disclosure"])
    print()
    print(f"database : {settings.database_url}")
    print(f"feedback : {config.FEEDBACK_PATH}  ({n_events} events)")
    print(f"catalogue: {recipes_path}")
    print()
    for summary in summaries:
        print(
            f"  local {summary['local_user_id']} -> model "
            f"{summary['model_user_id']}  {summary['n_ratings']:>3} ratings  "
            f"{summary['email']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())

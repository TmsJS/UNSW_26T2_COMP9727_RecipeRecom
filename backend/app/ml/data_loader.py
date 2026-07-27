"""STUB for the ML teammate.

Purpose
-------
Load the Food.com "Recipes and User Interactions" Kaggle dataset, clean it
per the design doc (section 2.2 Preprocessing), and populate the `Recipe`
and `Rating` SQL tables so the rest of the backend (recommender service,
API routes) can serve real data instead of the 5 sample recipes in
app/db/seed.py.

Expected preprocessing steps (per design doc):
- Drop records with missing/broken required fields.
- Lowercase + normalize ingredient name formatting.
- Map raw tags/categories into one of: "Vegetarian", "Vegan", "Non-Vegetarian".

This file intentionally contains no real implementation yet - only the
function signatures the rest of the app expects. Fill these in.
"""

from __future__ import annotations

from sqlalchemy.orm import Session


def load_recipes_from_csv(csv_path: str, db: Session, replace_existing: bool = False) -> int:
    """Load recipes from the Food.com recipes CSV into the `recipes` table.

    Args:
        csv_path: path to the raw recipes CSV (e.g. RAW_recipes.csv).
        db: an open SQLAlchemy session.
        replace_existing: if True, wipe the recipes table before loading.

    Returns:
        number of recipes inserted.

    Expected column mapping (adjust to the actual Kaggle CSV headers):
        id            -> Recipe.id (or let DB autoincrement + keep source id in tags/metadata)
        name          -> Recipe.name
        ingredients   -> Recipe.ingredients (list[str], lowercased/normalized)
        steps         -> Recipe.instructions (list[str])
        calories      -> Recipe.calories (from nutrition field)
        minutes       -> Recipe.cooking_time
        tags          -> Recipe.tags (list[str]) + derive Recipe.diet from tags
    """
    raise NotImplementedError("TODO(ml): implement Food.com recipe CSV loading")


def load_interactions_from_csv(csv_path: str, db: Session) -> int:
    """Load user-recipe interactions/ratings CSV into the `ratings` table.

    Args:
        csv_path: path to the raw interactions CSV (e.g. RAW_interactions.csv).
        db: an open SQLAlchemy session.

    Returns:
        number of ratings inserted.

    Note: Kaggle's `user_id`/`recipe_id` won't match our internal auto-increment
    ids. You'll likely need to either:
      (a) import interactions tied to synthetic/imported users, or
      (b) use this data only to *train* the collaborative model offline
          (see hybrid_model.py) rather than inserting rows into our `ratings`
          table 1:1.
    Option (b) is recommended - keep our `ratings` table for real in-app
    user activity, and use the raw Kaggle interactions CSV directly (e.g.
    with pandas) inside train_collaborative_model() below.
    """
    raise NotImplementedError("TODO(ml): implement Food.com interactions CSV loading")

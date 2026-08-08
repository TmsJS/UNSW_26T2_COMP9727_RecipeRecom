"""Adapter between the FastAPI/SQLAlchemy application and ``recsys``.

The model owns candidate generation and ranking. This module owns application
concerns: translating frontend values, isolating app user IDs from Food.com's
user namespace, mapping model cards to the API schema, and caching recommended
recipes in SQLite so the existing detail/rating endpoints keep working.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.recipe import Recipe
from app.schemas.recipe import RecipeRecommendation
from recsys import config
from recsys.engine import Recommender

# Re-exported from recsys.config so training and serving cannot drift apart.
MODEL_USER_ID_OFFSET = config.MODEL_USER_ID_OFFSET
PLACEHOLDER_IMAGE = "/recipe-placeholder.svg"

DIET_MAP = {
    "All Recipes": "all",
    "Vegetarian": "vegetarian",
    "Vegan": "vegan",
    "Non-Vegetarian": "omnivore",
    "Gluten-Free": "gluten-free",
}

CUISINE_TAGS = {
    "Australian": ["australian"],
    "Chinese": ["chinese"],
    "Indian": ["indian"],
    "Italian": ["italian"],
    "Japanese": ["japanese"],
    "Mediterranean": [
        "greek",
        "italian",
        "lebanese",
        "middle-eastern",
        "moroccan",
        "spanish",
        "turkish",
    ],
    "Mexican": ["mexican"],
    "Thai": ["thai"],
}

QUICK_FILTER_TAGS = {
    "High Protein": "high-protein",
    "Vegetable-Forward": "vegetables",
}


def to_model_user_id(user_id: int | None) -> int | None:
    """Keep local IDs separate from historical Food.com user IDs."""
    return None if user_id is None else MODEL_USER_ID_OFFSET + user_id


def to_model_diet(diet: str) -> str:
    try:
        return DIET_MAP[diet]
    except KeyError as exc:
        expected = ", ".join(DIET_MAP)
        raise ValueError(
            f"Unknown diet {diet!r}; expected one of: {expected}."
        ) from exc


def _sync_recipe(db: Session, card: dict[str, Any]) -> Recipe:
    """Insert/update a recommended recipe without touching rating aggregates."""
    recipe_id = int(card["recipe_id"])
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        recipe = Recipe(id=recipe_id)

    recipe.name = str(card["name"])
    recipe.image = PLACEHOLDER_IMAGE
    recipe.calories = float(card["calories"])
    recipe.cooking_time = int(card["minutes"])
    recipe.ingredients = list(card["ingredients"])
    recipe.instructions = list(card["steps"])
    recipe.diet = str(card["diet"])
    recipe.tags = []
    db.add(recipe)
    return recipe


def _to_recommendation(card: dict[str, Any]) -> RecipeRecommendation:
    return RecipeRecommendation(
        id=int(card["recipe_id"]),
        name=str(card["name"]),
        image=PLACEHOLDER_IMAGE,
        calories=float(card["calories"]),
        cookingTime=int(card["minutes"]),
        ingredients=list(card["ingredients"]),
        instructions=list(card["steps"]),
        diet=str(card["diet"]),
        matchPercentage=round(float(card["match_pct"])),
        missingIngredients=list(card["missing"]),
    )


def recommend(
    db: Session,
    recommender: Recommender,
    ingredients: list[str],
    diet: str,
    top_n: int = 5,
    user_id: int | None = None,
    cuisine: str | None = None,
    maximum_cooking_time: int | None = None,
    avoided_ingredients: list[str] | None = None,
    quick_filters: list[str] | None = None,
) -> list[RecipeRecommendation]:
    """Return model-ranked recipes in the frontend contract."""
    try:
        cuisine_tags = [] if cuisine is None else CUISINE_TAGS[cuisine]
        required_tags = [
            QUICK_FILTER_TAGS[quick_filter]
            for quick_filter in (quick_filters or [])
        ]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported recommendation filter: {exc.args[0]}"
        ) from exc

    cards = recommender.recommend(
        ingredients=ingredients,
        diet=to_model_diet(diet),
        user_id=to_model_user_id(user_id),
        top_n=top_n,
        maximum_minutes=maximum_cooking_time,
        avoided_ingredients=avoided_ingredients or [],
        any_tags=cuisine_tags,
        required_tags=required_tags,
    )

    for card in cards:
        _sync_recipe(db, card)
    if cards:
        db.commit()

    return [_to_recommendation(card) for card in cards]

"""Recommendation service - the single seam between the API and the ML
model. `app/api/recipes.py` only calls `recommend()` from here; it never
touches `app/ml/*` directly.

Currently implements a simple, non-ML content-based baseline (ingredient
overlap) so the `/api/recipes/recommendations` endpoint is fully usable
today. The one hook meant for the ML teammate is clearly marked below -
they only need to edit `app/ml/hybrid_model.py` and the single marked line
in `recommend()`.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.ml.hybrid_model import collaborative_model
from app.models.recipe import Recipe
from app.schemas.recipe import RecipeRecommendation

DIET_PASSTHROUGH = {"All Recipes", "Gluten-Free"}

# Weight for combining content-based and collaborative scores.
# Hybrid Score = ALPHA * content_score + (1 - ALPHA) * collaborative_score
ALPHA = 0.5


def _normalize(ingredient: str) -> str:
    return ingredient.strip().lower()


def content_based_score(user_ingredients: set[str], recipe: Recipe) -> float:
    """Ingredient-overlap similarity in [0, 1] between what the user has
    and what the recipe needs (Jaccard-style, per design doc section 3.1)."""
    recipe_ingredients = {_normalize(item) for item in recipe.ingredients}

    if not recipe_ingredients:
        return 0.0

    overlap = user_ingredients & recipe_ingredients
    return len(overlap) / len(recipe_ingredients)


def missing_ingredients(user_ingredients: set[str], recipe: Recipe) -> list[str]:
    return [
        ingredient
        for ingredient in recipe.ingredients
        if _normalize(ingredient) not in user_ingredients
    ]


def filter_by_diet(recipes: list[Recipe], diet: str) -> list[Recipe]:
    if diet in DIET_PASSTHROUGH:
        return recipes
    return [recipe for recipe in recipes if recipe.diet == diet]


def recommend(
    db: Session,
    ingredients: list[str],
    diet: str,
    top_n: int = 5,
    user_id: int | None = None,
) -> list[RecipeRecommendation]:
    """Return the top `top_n` recipes for the given ingredients/diet.

    Scoring is currently content-based only. The collaborative half is
    wired in below via `collaborative_model.predict(...)`, which currently
    always returns None (untrained stub) - see app/ml/hybrid_model.py.
    Once the ML teammate trains a real model, scores will automatically
    start blending in with no other code changes needed.
    """
    user_ingredient_set = {_normalize(item) for item in ingredients}

    all_recipes = db.query(Recipe).all()
    candidates = filter_by_diet(all_recipes, diet)

    if not candidates:
        candidates = all_recipes

    scored: list[tuple[float, Recipe]] = []
    for recipe in candidates:
        content_score = content_based_score(user_ingredient_set, recipe)

        # --- ML HOOK ---------------------------------------------------
        # The ML teammate implements CollaborativeModel.predict() in
        # app/ml/hybrid_model.py. It returns a 0-1 score or None (cold
        # start / untrained model), in which case we fall back to pure
        # content-based scoring for this recipe.
        collaborative_score = (
            collaborative_model.predict(user_id, recipe.id) if user_id is not None else None
        )
        # -----------------------------------------------------------------

        if collaborative_score is None:
            hybrid_score = content_score
        else:
            hybrid_score = ALPHA * content_score + (1 - ALPHA) * collaborative_score

        scored.append((hybrid_score, recipe))

    scored.sort(key=lambda pair: pair[0], reverse=True)

    top_recipes = scored[:top_n]

    results: list[RecipeRecommendation] = []
    for score, recipe in top_recipes:
        results.append(
            RecipeRecommendation(
                id=recipe.id,
                name=recipe.name,
                image=recipe.image,
                calories=recipe.calories,
                cookingTime=recipe.cooking_time,
                ingredients=recipe.ingredients,
                instructions=recipe.instructions,
                diet=recipe.diet,
                matchPercentage=round(score * 100),
                missingIngredients=missing_ingredients(user_ingredient_set, recipe),
            )
        )

    return results

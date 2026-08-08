"""Recipe browsing + recommendation endpoints.

`POST /api/recipes/recommendations` is the main connection point for the
frontend's ingredient search (see src/App.tsx handleFindRecipes), and
internally the connection point to the ML model via
app/services/recommender.py.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional, get_recommender
from app.db.session import get_db
from app.models.recipe import Recipe
from app.models.user import User
from app.schemas.recipe import RecipeDetail, RecipeRecommendation, RecommendationRequest
from app.services.recommender import recommend
from recsys.engine import Recommender

router = APIRouter(prefix="/api/recipes", tags=["recipes"])


@router.post("/recommendations", response_model=list[RecipeRecommendation])
def get_recommendations(
    payload: RecommendationRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
    recommender: Recommender = Depends(get_recommender),
) -> list[RecipeRecommendation]:
    try:
        return recommend(
            db=db,
            recommender=recommender,
            ingredients=payload.ingredients,
            diet=payload.diet,
            top_n=payload.topN,
            user_id=current_user.id if current_user else None,
            cuisine=payload.cuisine,
            maximum_cooking_time=payload.maximumCookingTime,
            avoided_ingredients=payload.avoidedIngredients,
            quick_filters=payload.quickFilters,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.get("", response_model=list[RecipeDetail])
def list_recipes(db: Session = Depends(get_db)) -> list[RecipeDetail]:
    recipes = db.query(Recipe).all()
    return [_to_detail(recipe) for recipe in recipes]


@router.get("/{recipe_id}", response_model=RecipeDetail)
def get_recipe(recipe_id: int, db: Session = Depends(get_db)) -> RecipeDetail:
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")
    return _to_detail(recipe)


def _to_detail(recipe: Recipe) -> RecipeDetail:
    return RecipeDetail(
        id=recipe.id,
        name=recipe.name,
        image=recipe.image,
        calories=recipe.calories,
        cookingTime=recipe.cooking_time,
        ingredients=recipe.ingredients,
        instructions=recipe.instructions,
        diet=recipe.diet,
        averageRating=recipe.average_rating,
        ratingCount=recipe.rating_count,
    )

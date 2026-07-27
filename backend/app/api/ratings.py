"""Recipe rating/review endpoints. This is the live in-app source of
user-item interaction data the ML teammate's collaborative model can be
trained on (see app/models/rating.py and app/ml/README.md)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.rating import Rating
from app.models.recipe import Recipe
from app.models.user import User
from app.schemas.rating import RatingCreate, RatingOut

router = APIRouter(prefix="/api/recipes", tags=["ratings"])


def _recalculate_recipe_aggregate(db: Session, recipe: Recipe) -> None:
    ratings = db.query(Rating).filter(Rating.recipe_id == recipe.id).all()
    recipe.rating_count = len(ratings)
    recipe.average_rating = (
        round(sum(r.rating for r in ratings) / len(ratings), 2) if ratings else 0.0
    )
    db.add(recipe)


@router.get("/{recipe_id}/ratings", response_model=list[RatingOut])
def list_ratings(recipe_id: int, db: Session = Depends(get_db)) -> list[RatingOut]:
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    ratings = db.query(Rating).filter(Rating.recipe_id == recipe_id).all()
    return ratings


@router.post("/{recipe_id}/ratings", response_model=RatingOut)
def upsert_rating(
    recipe_id: int,
    payload: RatingCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RatingOut:
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    existing_rating = (
        db.query(Rating)
        .filter(Rating.recipe_id == recipe_id, Rating.user_id == current_user.id)
        .first()
    )

    if existing_rating is not None:
        existing_rating.rating = payload.rating
        existing_rating.review = payload.review
        db.add(existing_rating)
        rating_row = existing_rating
    else:
        rating_row = Rating(
            recipe_id=recipe_id,
            user_id=current_user.id,
            rating=payload.rating,
            review=payload.review,
        )
        db.add(rating_row)

    db.commit()
    db.refresh(rating_row)

    _recalculate_recipe_aggregate(db, recipe)
    db.commit()

    return rating_row

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RatingCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    review: str | None = Field(default=None, max_length=2000)


class RatingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    userId: int = Field(validation_alias="user_id")
    recipeId: int = Field(validation_alias="recipe_id")
    rating: int
    review: str | None
    createdAt: datetime = Field(validation_alias="created_at")

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SearchHistoryCreate(BaseModel):
    """Matches the frontend's `SearchHistoryItem` type minus id/searchedAt,
    which the server generates (src/types/searchHistory.ts)."""

    ingredients: list[str]
    selectedDiet: str
    recommendedRecipeIds: list[int]


class SearchHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    ingredients: list[str]
    selectedDiet: str = Field(validation_alias="selected_diet")
    searchedAt: datetime = Field(validation_alias="searched_at")
    recommendedRecipeIds: list[int] = Field(validation_alias="recommended_recipe_ids")

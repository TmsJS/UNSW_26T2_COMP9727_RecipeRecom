from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

DietLiteral = str  # "Vegetarian" | "Vegan" | "Non-Vegetarian"
CuisinePreference = Literal[
    "Australian",
    "Chinese",
    "Indian",
    "Italian",
    "Japanese",
    "Mediterranean",
    "Mexican",
    "Thai",
]
QuickFilter = Literal["High Protein", "Vegetable-Forward"]
AvoidedIngredient = Annotated[str, Field(min_length=1, max_length=120)]


class RecipeBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    image: str
    calories: float
    cookingTime: int
    ingredients: list[str]
    instructions: list[str]
    diet: str


class RecipeDetail(RecipeBase):
    """Full recipe detail, including aggregate rating info for the
    "View Full Recipe" page."""

    averageRating: float
    ratingCount: int


class RecipeRecommendation(RecipeBase):
    """Recipe shape returned by the recommendation endpoint - matches the
    frontend's `Recipe` type (src/types/recipe.ts) exactly, including the
    per-request computed fields."""

    matchPercentage: int
    missingIngredients: list[str]


class RecommendationRequest(BaseModel):
    ingredients: list[str] = Field(min_length=1)
    diet: str = "All Recipes"
    topN: int = Field(default=5, ge=1, le=20)
    cuisine: CuisinePreference | None = None
    maximumCookingTime: int | None = Field(default=None, ge=1, le=300)
    avoidedIngredients: list[AvoidedIngredient] = Field(
        default_factory=list,
        max_length=30,
    )
    quickFilters: list[QuickFilter] = Field(default_factory=list, max_length=2)

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.recipe import RecipeRecommendation


class StudyRecommendationRequest(BaseModel):
    ingredients: list[str] = Field(min_length=1, max_length=30)
    diet: str = "All Recipes"
    consentAccepted: bool
    consentVersion: str = Field(min_length=1, max_length=32)

    @field_validator("consentAccepted")
    @classmethod
    def consent_must_be_accepted(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Consent must be accepted before starting the study.")
        return value

    @field_validator("ingredients")
    @classmethod
    def clean_ingredients(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if not cleaned:
            raise ValueError("Add at least one ingredient.")
        return cleaned


class StudyRecommendationOut(BaseModel):
    sessionId: str
    recommendations: list[RecipeRecommendation]
    modelVersion: str
    responseTimeMs: int


class StudyResponseCreate(BaseModel):
    selectedRecipeId: int | None = None
    relevance: int = Field(ge=1, le=5)
    usefulness: int = Field(ge=1, le=5)
    acceptance: int = Field(ge=1, le=5)
    easeOfUse: int = Field(ge=1, le=5)
    satisfaction: int = Field(ge=1, le=5)
    optionalComment: str | None = Field(default=None, max_length=2000)


class StudyResponseOut(BaseModel):
    sessionId: str
    selectedRecipeId: int | None
    selectedRank: int | None
    submittedAt: datetime


class StudyStatusOut(BaseModel):
    completed: bool

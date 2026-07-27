"""Endpoints for the final-hybrid online user study."""

from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_recommender
from app.db.session import get_db
from app.models.user_study import StudyResponse, StudySession
from app.models.user import User
from app.schemas.user_study import (
    StudyRecommendationOut,
    StudyRecommendationRequest,
    StudyResponseCreate,
    StudyResponseOut,
    StudyStatusOut,
)
from app.services.recommender import recommend
from recsys.engine import Recommender

router = APIRouter(prefix="/api/study", tags=["user study"])
STUDY_TOP_N = 5


def _has_completed_study(db: Session, user_id: int) -> bool:
    return (
        db.query(StudyResponse.id).filter(StudyResponse.user_id == user_id).first()
        is not None
    )


@router.get("/status", response_model=StudyStatusOut)
def get_study_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StudyStatusOut:
    return StudyStatusOut(completed=_has_completed_study(db, current_user.id))


@router.post("/recommendations", response_model=StudyRecommendationOut)
def create_study_recommendations(
    payload: StudyRecommendationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    recommender: Recommender = Depends(get_recommender),
) -> StudyRecommendationOut:
    if _has_completed_study(db, current_user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already completed this user study.",
        )

    started_at = perf_counter()
    try:
        recommendations = recommend(
            db=db,
            recommender=recommender,
            ingredients=payload.ingredients,
            diet=payload.diet,
            top_n=STUDY_TOP_N,
            user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    response_time_ms = round((perf_counter() - started_at) * 1000)
    if len(recommendations) != STUDY_TOP_N:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The study requires exactly five recommendations. Try another search.",
        )

    model_version = str(
        getattr(recommender, "meta", {}).get("built_at", "unknown")
    )
    study_session = StudySession(
        user_id=current_user.id,
        ingredients=payload.ingredients,
        selected_diet=payload.diet,
        recommended_recipe_ids=[recipe.id for recipe in recommendations],
        model_version=model_version,
        response_time_ms=response_time_ms,
        consent_version=payload.consentVersion,
    )
    db.add(study_session)
    db.commit()
    db.refresh(study_session)

    return StudyRecommendationOut(
        sessionId=study_session.id,
        recommendations=recommendations,
        modelVersion=model_version,
        responseTimeMs=response_time_ms,
    )


@router.post(
    "/sessions/{session_id}/response",
    response_model=StudyResponseOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_study_response(
    session_id: str,
    payload: StudyResponseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StudyResponseOut:
    study_session = db.get(StudySession, session_id)
    if study_session is None or study_session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Study session not found.",
        )
    if study_session.response is not None or _has_completed_study(db, current_user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already completed this user study.",
        )

    recipe_ids = [int(recipe_id) for recipe_id in study_session.recommended_recipe_ids]
    if (
        payload.selectedRecipeId is not None
        and payload.selectedRecipeId not in recipe_ids
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The selected recipe was not in this session's Top-5.",
        )

    selected_rank = (
        recipe_ids.index(payload.selectedRecipeId) + 1
        if payload.selectedRecipeId is not None
        else None
    )
    optional_comment = (
        payload.optionalComment.strip() if payload.optionalComment else None
    )
    response = StudyResponse(
        session_id=study_session.id,
        user_id=current_user.id,
        selected_recipe_id=payload.selectedRecipeId,
        selected_rank=selected_rank,
        relevance=payload.relevance,
        usefulness=payload.usefulness,
        acceptance=payload.acceptance,
        ease_of_use=payload.easeOfUse,
        satisfaction=payload.satisfaction,
        optional_comment=optional_comment or None,
    )
    db.add(response)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already completed this user study.",
        ) from exc
    db.refresh(response)

    return StudyResponseOut(
        sessionId=response.session_id,
        selectedRecipeId=response.selected_recipe_id,
        selectedRank=response.selected_rank,
        submittedAt=response.submitted_at,
    )

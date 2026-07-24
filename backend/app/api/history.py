"""Per-user search history endpoints, replacing the frontend's
localStorage-based history (see src/App.tsx readSearchHistory /
writeSearchHistory and src/pages/History.tsx)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.search_history import SearchHistory
from app.models.user import User
from app.schemas.history import SearchHistoryCreate, SearchHistoryOut

router = APIRouter(prefix="/api/history", tags=["history"])


def _to_out(item: SearchHistory) -> SearchHistoryOut:
    return SearchHistoryOut(
        id=str(item.id),
        ingredients=item.ingredients,
        selectedDiet=item.selected_diet,
        searchedAt=item.searched_at,
        recommendedRecipeIds=item.recommended_recipe_ids,
    )


@router.get("", response_model=list[SearchHistoryOut])
def list_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SearchHistoryOut]:
    items = (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == current_user.id)
        .order_by(SearchHistory.searched_at.desc())
        .all()
    )
    return [_to_out(item) for item in items]


@router.post("", response_model=SearchHistoryOut)
def create_history_item(
    payload: SearchHistoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SearchHistoryOut:
    item = SearchHistory(
        user_id=current_user.id,
        ingredients=payload.ingredients,
        selected_diet=payload.selectedDiet,
        recommended_recipe_ids=payload.recommendedRecipeIds,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_out(item)


@router.delete("/{history_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_history_item(
    history_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    item = db.get(SearchHistory, history_id)
    if item is None or item.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Search not found")

    db.delete(item)
    db.commit()


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    db.query(SearchHistory).filter(SearchHistory.user_id == current_user.id).delete()
    db.commit()

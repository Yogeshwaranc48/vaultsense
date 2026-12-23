from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.models.schemas import BudgetCreateRequest, BudgetUpdateRequest
from app.services.budget_service import BudgetService

router = APIRouter(prefix="/api/budgets", tags=["Budgets"])


@router.get("")
def list_budgets(
    month: Optional[str] = Query(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"budgets": BudgetService(db).list_budgets(user_id, month=month)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    budget = BudgetService(db).create_budget(user_id, payload.model_dump())
    return {"budget": budget}


@router.patch("/{budget_id}")
def update_budget(
    budget_id: str,
    payload: BudgetUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    budget = BudgetService(db).update_budget(user_id, budget_id, payload.model_dump(exclude_unset=True))
    return {"budget": budget}


@router.delete("/{budget_id}")
def delete_budget(
    budget_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    BudgetService(db).delete_budget(user_id, budget_id)
    return {"message": "Budget deleted."}

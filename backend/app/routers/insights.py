from typing import Optional
from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.models.schemas import SubscriptionConfirmRequest
from app.services.insight_service import InsightService

router = APIRouter(prefix="/api/insights", tags=["Insights & Behaviour"])


@router.get("/monthly")
def get_monthly_insights(
    month: Optional[str] = Query(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return InsightService(db).get_monthly_insights(user_id, month=month)


@router.get("/behaviour")
def get_spending_behaviour(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return InsightService(db).get_spending_behaviour(user_id)


@router.post("/subscriptions/{recurring_id}/confirm")
def confirm_subscription(
    recurring_id: str,
    payload: SubscriptionConfirmRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return InsightService(db).confirm_recurring_payment(
        user_id=user_id,
        recurring_id=recurring_id,
        confirmed_by_user=payload.confirmed_by_user,
        dismissed=payload.dismissed,
    )

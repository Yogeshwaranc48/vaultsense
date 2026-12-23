from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.models.schemas import (
    MerchantMergeRequest,
    SavingsEstimateRequest,
    SubscriptionReviewRequest,
)
from app.services.demo_data_service import DemoDataService
from app.services.subscription_analytics_service import SubscriptionAnalyticsService

router = APIRouter(prefix="/api/subscriptions", tags=["Subscriptions & F-II Intelligence"])


@router.get("")
def get_subscription_intelligence(
    demo: bool = Query(default=False),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return SubscriptionAnalyticsService(db, demo=demo).sync_and_get_intelligence(user_id)


@router.post("/{recurring_id}/review")
def review_subscription(
    recurring_id: str,
    payload: SubscriptionReviewRequest,
    demo: bool = Query(default=False),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return SubscriptionAnalyticsService(db, demo=demo).update_review_status(
        user_id=user_id,
        recurring_id=recurring_id,
        user_status=payload.user_status,
        notes=payload.notes,
    )


@router.post("/merchants/merge")
def merge_merchant_alias(
    payload: MerchantMergeRequest,
    demo: bool = Query(default=False),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return SubscriptionAnalyticsService(db, demo=demo).merge_merchant_alias(
        user_id=user_id,
        source_merchant=payload.source_merchant,
        target_merchant=payload.target_merchant,
    )


@router.post("/savings-estimate")
def estimate_savings(
    payload: SavingsEstimateRequest,
    demo: bool = Query(default=False),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return SubscriptionAnalyticsService(db, demo=demo).calculate_savings_estimate(
        user_id=user_id,
        recurring_ids=payload.recurring_ids,
    )


@router.post("/demo/preview")
def preview_demo_statement(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    _ = user_id
    return DemoDataService(db).preview_demo_csv()


@router.post("/demo/run")
def run_demo_statement(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return DemoDataService(db).run_demo_pipeline(user_id)


@router.post("/demo/reset")
def reset_demo_statement(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return DemoDataService(db).reset_demo(user_id)

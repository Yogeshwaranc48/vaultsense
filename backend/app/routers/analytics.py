from typing import Optional
from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.database import VALID_CATEGORY_NAMES, get_database
from app.core.dependencies import get_current_user_id
from app.services.analytics_service import AnalyticsService
from app.services.categorisation_service import CategorisationService

router = APIRouter(prefix="/api/analytics", tags=["Analytics & ML"])


@router.get("/overview")
def get_overview(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    month: Optional[str] = Query(default=None),
    year: Optional[int] = Query(default=None),
    category: Optional[str] = Query(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return AnalyticsService(db).get_overview(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        month=month,
        year=year,
        category=category,
    )


@router.get("/monthly")
def get_monthly(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    overview = AnalyticsService(db).get_overview(user_id)
    return {"monthly_trends": overview["monthly_trends"]}


@router.get("/categories")
def get_categories(
    month: Optional[str] = Query(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    data = AnalyticsService(db).get_categories_summary(user_id, month=month)
    data["available_categories"] = VALID_CATEGORY_NAMES + ["Uncategorized"]
    return data


@router.get("/trends")
def get_trends(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    overview = AnalyticsService(db).get_overview(user_id)
    return {
        "monthly_trends": overview["monthly_trends"],
        "daily_patterns": overview["daily_patterns"],
        "top_merchants": overview["top_merchants"],
    }


@router.get("/health-score")
def get_health_score(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return AnalyticsService(db).compute_financial_health_score(user_id)


@router.get("/ml/metrics")
def get_ml_metrics(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"model": CategorisationService(db).get_latest_metrics()}


@router.post("/ml/retrain")
def retrain_ml_model(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"model": CategorisationService(db).retrain_with_user_corrections(user_id)}

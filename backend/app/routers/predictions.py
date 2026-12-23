from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.services.forecasting_service import ForecastingService

router = APIRouter(prefix="/api/predictions", tags=["Savings Prediction"])


@router.get("/savings")
def get_savings_prediction(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return ForecastingService(db).predict_savings(user_id)

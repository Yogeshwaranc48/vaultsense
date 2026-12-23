from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.models.schemas import AnomalyActionRequest
from app.services.anomaly_service import AnomalyService

router = APIRouter(prefix="/api/anomalies", tags=["Anomaly Detection"])


@router.get("")
def list_anomalies(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"anomalies": AnomalyService(db).list_anomalies(user_id)}


@router.post("/scan")
def scan_anomalies(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"anomalies": AnomalyService(db).scan_user_transactions(user_id)}


@router.post("/{alert_id}/dismiss")
def update_anomaly_status(
    alert_id: str,
    payload: AnomalyActionRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"anomaly": AnomalyService(db).update_status(user_id, alert_id, payload.status)}

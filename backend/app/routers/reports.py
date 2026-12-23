from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse
from pymongo.database import Database

from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.models.schemas import ReportGenerateRequest
from app.services.report_service import ReportService

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_report(
    payload: ReportGenerateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    report = ReportService(db).generate_report(
        user_id=user_id,
        report_type=payload.report_type,
        fmt=payload.format,
        month=payload.month,
        year=payload.year,
        category=payload.category,
    )
    return {"report": report}


@router.get("")
def list_reports(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"reports": ReportService(db).list_reports(user_id)}


@router.get("/{report_id}/download")
def download_report(
    report_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    file_path, media_type, filename = ReportService(db).get_report_file(user_id, report_id)
    return FileResponse(path=str(file_path), media_type=media_type, filename=filename)

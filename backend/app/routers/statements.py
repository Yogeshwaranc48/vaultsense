import json
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from pymongo.database import Database

from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.models.schemas import StatementConfirmRequest
from app.services.statement_service import StatementService

router = APIRouter(prefix="/api/statements", tags=["Statements"])


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_statement(
    file: UploadFile = File(...),
    pdf_password: Optional[str] = Form(default=None),
    column_mapping: Optional[str] = Form(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    content = await file.read()
    parsed_mapping = None
    if column_mapping:
        try:
            raw_map = json.loads(column_mapping)
            if isinstance(raw_map, dict):
                parsed_mapping = {str(k): int(v) for k, v in raw_map.items() if v is not None and v != ""}
        except Exception:
            parsed_mapping = None
    service = StatementService(db)
    statement = service.upload_and_extract(
        user_id=user_id,
        filename=file.filename or "statement",
        content=content,
        pdf_password=pdf_password,
        column_mapping=parsed_mapping,
    )
    return {"statement": statement}


@router.post("/inspect-columns")
async def inspect_statement_columns(
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    _ = user_id
    content = await file.read()
    return StatementService(db).inspect_columns(file.filename or "statement.csv", content)


@router.get("")
def list_statements(
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"statements": StatementService(db).list_statements(user_id)}


@router.get("/{statement_id}")
def get_statement(
    statement_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"statement": StatementService(db).get_statement(user_id, statement_id)}


@router.post("/{statement_id}/confirm")
def confirm_statement(
    statement_id: str,
    payload: StatementConfirmRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    rows = [r.model_dump() for r in payload.transactions]
    result = StatementService(db).confirm_statement(user_id, statement_id, rows)
    return {"statement": result}


@router.delete("/{statement_id}")
def delete_statement(
    statement_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    StatementService(db).delete_statement(user_id, statement_id)
    return {"message": "Statement deleted."}

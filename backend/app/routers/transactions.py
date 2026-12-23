from typing import Optional
from fastapi import APIRouter, Depends, Query, Response, status
from pymongo.database import Database

from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.models.schemas import TransactionCreateRequest, TransactionUpdateRequest
from app.services.transaction_service import TransactionService

router = APIRouter(prefix="/api/transactions", tags=["Transactions"])


@router.get("")
def list_transactions(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    transaction_type: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    needs_verification: Optional[bool] = Query(default=None),
    sort_by: str = Query(default="transaction_date"),
    sort_order: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=200),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return TransactionService(db).list_transactions(
        user_id=user_id,
        search=search,
        category=category,
        transaction_type=transaction_type,
        start_date=start_date,
        end_date=end_date,
        needs_verification=needs_verification,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        limit=limit,
    )


@router.get("/export")
def export_transactions_csv(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    transaction_type: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    csv_data = TransactionService(db).export_csv(
        user_id=user_id,
        search=search,
        category=category,
        transaction_type=transaction_type,
        start_date=start_date,
        end_date=end_date,
    )
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=vaultsense_transactions.csv"},
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    tx = TransactionService(db).create_manual_transaction(user_id, payload.model_dump())
    return {"transaction": tx}


@router.get("/{transaction_id}")
def get_transaction(
    transaction_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    return {"transaction": TransactionService(db).get_transaction(user_id, transaction_id)}


@router.patch("/{transaction_id}")
def update_transaction(
    transaction_id: str,
    payload: TransactionUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    tx = TransactionService(db).update_transaction(
        user_id, transaction_id, payload.model_dump(exclude_unset=True)
    )
    return {"transaction": tx}


@router.delete("/{transaction_id}")
def delete_transaction(
    transaction_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Database = Depends(get_database),
):
    TransactionService(db).delete_transaction(user_id, transaction_id)
    return {"message": "Transaction deleted."}

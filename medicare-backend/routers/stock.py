"""Stock inventory management endpoints."""

from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from database import get_db
from models.stock import StockAdjustRequest, StockRefillRequest, StockSummaryItem, StockTransactionResponse
from routers.deps import get_current_user_id
from services import stock_service

router = APIRouter(prefix="/api/v1/stock", tags=["Medicine Stock"])


@router.get("", response_model=list[StockSummaryItem])
def stock_summary(
    patient_id: str | None = Query(default=None),
    low_stock_only: bool = Query(default=False),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> list[StockSummaryItem]:
    return stock_service.list_stock_summary(
        db,
        user_id,
        patient_id=patient_id,
        low_stock_only=low_stock_only,
    )


@router.get("/transactions", response_model=list[StockTransactionResponse])
def stock_transactions(
    patient_id: str | None = Query(default=None),
    medicine_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> list[StockTransactionResponse]:
    return stock_service.list_stock_transactions(
        db,
        user_id,
        patient_id=patient_id,
        medicine_id=medicine_id,
        limit=limit,
    )


@router.post("/{medicine_id}/refill", response_model=StockSummaryItem)
def refill_stock(
    medicine_id: str,
    payload: StockRefillRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> StockSummaryItem:
    return stock_service.refill_medicine_stock(db, user_id, medicine_id, payload)


@router.post("/{medicine_id}/adjust", response_model=StockSummaryItem)
def adjust_stock(
    medicine_id: str,
    payload: StockAdjustRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> StockSummaryItem:
    return stock_service.adjust_medicine_stock(db, user_id, medicine_id, payload)

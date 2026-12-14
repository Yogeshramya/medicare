"""Stock management schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class StockRefillRequest(BaseModel):
    quantity: float = Field(..., gt=0, le=100_000)
    notes: str = Field(default="Refill added", max_length=300)


class StockAdjustRequest(BaseModel):
    new_stock: float = Field(..., ge=0, le=100_000)
    reason: str = Field(default="Manual stock adjustment", max_length=300)


class StockTransactionResponse(BaseModel):
    id: str
    user_id: str
    patient_id: str
    medicine_id: str
    medicine_name: str = ""
    medication_log_id: str | None = None
    transaction_type: Literal["Consumption", "Refill", "Adjustment", "Initial"]
    quantity: float
    previous_stock: float
    remaining_stock: float
    notes: str = ""
    created_at: datetime


class StockSummaryItem(BaseModel):
    medicine_id: str
    patient_id: str
    medicine_name: str
    medicine_type: str
    dosage: str
    stock: float
    stock_unit: str
    quantity_per_dose: float
    low_stock_threshold: float
    is_low_stock: bool
    is_out_of_stock: bool
    estimated_remaining_days: float | None = None
    daily_consumption_rate: float
    active: bool

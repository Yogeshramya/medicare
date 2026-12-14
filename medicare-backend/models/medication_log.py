"""Medication log and reminder action schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DoseActionRequest(BaseModel):
    notes: str = Field(default="", max_length=500)


class SnoozeDoseRequest(BaseModel):
    snooze_minutes: int = Field(default=5, ge=1, le=120)
    notes: str = Field(default="", max_length=500)


class MedicationLogResponse(BaseModel):
    id: str
    user_id: str
    patient_id: str
    patient_name: str = ""
    medicine_id: str
    medicine_name: str
    medicine_type: str = "Tablet"
    dosage: str
    quantity_per_dose: float
    instructions: str = "As prescribed"
    scheduled_at: datetime
    local_date: str
    local_time: str = ""
    timezone: str
    taken_at: datetime | None = None
    status: str
    snoozed_until: datetime | None = None
    snooze_count: int = 0
    last_notified_at: datetime | None = None
    stock_deducted: bool = False
    notes: str = ""
    created_at: datetime
    updated_at: datetime


class DoseActionResponse(BaseModel):
    log: MedicationLogResponse
    stock_remaining: float | None = None
    low_stock_alert: bool = False
    out_of_stock: bool = False
    message: str


class PaginatedHistoryResponse(BaseModel):
    items: list[MedicationLogResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

"""Schedule, reminders, dose actions, and history endpoints."""

from __future__ import annotations

from datetime import date

from bson import ObjectId
from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from database import get_db
from models.medication_log import (
    DoseActionRequest,
    DoseActionResponse,
    MedicationLogResponse,
    PaginatedHistoryResponse,
    SnoozeDoseRequest,
)
from routers.deps import get_current_user_id
from services import reminder_service

router = APIRouter(prefix="/api/v1/schedule", tags=["Schedule & Reminders"])


@router.get("/today", response_model=list[MedicationLogResponse])
def today_schedule(
    patient_id: str | None = Query(default=None),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> list[MedicationLogResponse]:
    return reminder_service.get_today_schedule(db, user_id, patient_id=patient_id)


@router.get("/reminders", response_model=list[MedicationLogResponse])
def active_reminders(
    patient_id: str | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=168),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> list[MedicationLogResponse]:
    return reminder_service.get_active_reminders(
        db,
        user_id,
        patient_id=patient_id,
        include_upcoming_hours=hours,
    )


@router.get("/due", response_model=list[MedicationLogResponse])
def due_reminders(
    patient_id: str | None = Query(default=None),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> list[MedicationLogResponse]:
    return reminder_service.get_due_reminders_now(db, user_id, patient_id=patient_id)


@router.get("/history", response_model=PaginatedHistoryResponse)
def medication_history(
    patient_id: str | None = Query(default=None),
    medicine_name: str | None = Query(default=None),
    status: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> PaginatedHistoryResponse:
    return reminder_service.query_medication_history(
        db,
        user_id,
        patient_id=patient_id,
        medicine_name=medicine_name,
        status=status,
        start_date=start_date,
        end_date=end_date,
        search=search,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.post("/{log_id}/take", response_model=DoseActionResponse)
def mark_taken(
    log_id: str,
    payload: DoseActionRequest | None = None,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> DoseActionResponse:
    return reminder_service.mark_dose_taken(db, user_id, log_id, payload)


@router.post("/{log_id}/snooze", response_model=DoseActionResponse)
def snooze(
    log_id: str,
    payload: SnoozeDoseRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> DoseActionResponse:
    return reminder_service.snooze_dose(db, user_id, log_id, payload)


@router.post("/{log_id}/skip", response_model=DoseActionResponse)
def skip(
    log_id: str,
    payload: DoseActionRequest | None = None,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> DoseActionResponse:
    return reminder_service.skip_dose(db, user_id, log_id, payload)


@router.post("/{log_id}/dismiss", response_model=DoseActionResponse)
def dismiss(
    log_id: str,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> DoseActionResponse:
    return reminder_service.dismiss_reminder(db, user_id, log_id)

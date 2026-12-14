"""Reminder querying, dose confirmation, snoozing, skipping, and history."""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database

from database import mongo_manager, serialize_doc, to_object_id
from models.medication_log import (
    DoseActionRequest,
    DoseActionResponse,
    MedicationLogResponse,
    PaginatedHistoryResponse,
    SnoozeDoseRequest,
)
from services.patient_service import ConflictError, NotFoundError
from services.scheduler_service import ensure_upcoming_logs_for_user, refresh_dose_statuses
from services.stock_service import deduct_stock_for_confirmed_dose
from utils.date_utils import ensure_utc, patient_today, utc_now


def _enrich_logs(db: Database, user_id: ObjectId, docs: list[dict[str, Any]]) -> list[MedicationLogResponse]:
    if not docs:
        return []
    patient_ids = {d["patient_id"] for d in docs}
    patient_map = {
        p["_id"]: p.get("name", "Patient")
        for p in db.patients.find({"_id": {"$in": list(patient_ids)}, "user_id": user_id}, {"name": 1})
    }
    items: list[MedicationLogResponse] = []
    for doc in docs:
        s = serialize_doc(doc)
        assert s is not None
        s["patient_name"] = patient_map.get(doc["patient_id"], "Patient")
        items.append(MedicationLogResponse(**s))
    return items


def get_log_or_404(db: Database, user_id: ObjectId, log_id: str) -> dict[str, Any]:
    lid = to_object_id(log_id, "log_id")
    doc = db.medication_logs.find_one({"_id": lid, "user_id": user_id})
    if not doc:
        raise NotFoundError("Scheduled medication dose not found.")
    return doc


def get_today_schedule(
    db: Database,
    user_id: ObjectId,
    patient_id: str | None = None,
    now_utc: datetime | None = None,
) -> list[MedicationLogResponse]:
    now = ensure_utc(now_utc) if now_utc else utc_now()
    pid = to_object_id(patient_id, "patient_id") if patient_id else None
    ensure_upcoming_logs_for_user(db, user_id, pid, horizon_days=2, now_utc=now)
    refresh_dose_statuses(db, user_id, pid, now_utc=now)

    if pid is not None:
        patient = db.patients.find_one({"_id": pid, "user_id": user_id})
        if not patient:
            raise NotFoundError("Patient profile not found.")
        today_str = patient_today(patient.get("timezone", "Asia/Kolkata"), now).isoformat()
        query: dict[str, Any] = {
            "user_id": user_id,
            "patient_id": pid,
            "local_date": today_str,
            "status": {"$ne": "Cancelled"},
        }
    else:
        patients = list(db.patients.find({"user_id": user_id}))
        or_clauses = [
            {
                "patient_id": p["_id"],
                "local_date": patient_today(p.get("timezone", "Asia/Kolkata"), now).isoformat(),
            }
            for p in patients
        ]
        if not or_clauses:
            return []
        query = {"user_id": user_id, "$or": or_clauses, "status": {"$ne": "Cancelled"}}

    docs = list(db.medication_logs.find(query).sort("scheduled_at", 1))
    return _enrich_logs(db, user_id, docs)


def get_active_reminders(
    db: Database,
    user_id: ObjectId,
    patient_id: str | None = None,
    include_upcoming_hours: int = 24,
    now_utc: datetime | None = None,
) -> list[MedicationLogResponse]:
    """Return due, overdue, snoozed, and near-upcoming doses for reminder scheduling/popups."""
    now = ensure_utc(now_utc) if now_utc else utc_now()
    pid = to_object_id(patient_id, "patient_id") if patient_id else None
    ensure_upcoming_logs_for_user(db, user_id, pid, horizon_days=2, now_utc=now)
    refresh_dose_statuses(db, user_id, pid, now_utc=now)

    horizon = now + timedelta(hours=include_upcoming_hours)
    query: dict[str, Any] = {
        "user_id": user_id,
        "$or": [
            {"status": {"$in": ["Due", "Overdue", "Snoozed"]}},
            {"status": "Upcoming", "scheduled_at": {"$lte": horizon}},
        ],
    }
    if pid is not None:
        query["patient_id"] = pid

    docs = list(db.medication_logs.find(query).sort("scheduled_at", 1))
    return _enrich_logs(db, user_id, docs)


def get_due_reminders_now(
    db: Database,
    user_id: ObjectId,
    patient_id: str | None = None,
    now_utc: datetime | None = None,
) -> list[MedicationLogResponse]:
    """Return doses that currently require user notification (Due or Overdue, not recently notified)."""
    now = ensure_utc(now_utc) if now_utc else utc_now()
    pid = to_object_id(patient_id, "patient_id") if patient_id else None
    ensure_upcoming_logs_for_user(db, user_id, pid, horizon_days=1, now_utc=now)
    refresh_dose_statuses(db, user_id, pid, now_utc=now)

    query: dict[str, Any] = {
        "user_id": user_id,
        "status": {"$in": ["Due", "Overdue"]},
    }
    if pid is not None:
        query["patient_id"] = pid

    docs = list(db.medication_logs.find(query).sort("scheduled_at", 1))
    return _enrich_logs(db, user_id, docs)


def mark_dose_taken(
    db: Database,
    user_id: ObjectId,
    log_id: str,
    payload: DoseActionRequest | None = None,
    now_utc: datetime | None = None,
) -> DoseActionResponse:
    """Confirm dose taken by user and deduct medicine stock once (idempotently)."""
    now = ensure_utc(now_utc) if now_utc else utc_now()
    existing = get_log_or_404(db, user_id, log_id)

    if existing["status"] == "Cancelled":
        raise ConflictError("Cancelled doses cannot be marked as taken.")

    notes = payload.notes.strip() if payload and payload.notes else existing.get("notes", "")

    # Idempotent fast path if already confirmed & stock deducted
    if existing["status"] == "Taken" and existing.get("stock_deducted", False):
        med = db.medicines.find_one({"_id": existing["medicine_id"], "user_id": user_id})
        stock_val = float(med.get("stock", 0.0)) if med else None
        thresh = float(med.get("low_stock_threshold", 0.0)) if med else 0.0
        enriched = _enrich_logs(db, user_id, [existing])[0]
        return DoseActionResponse(
            log=enriched,
            stock_remaining=stock_val,
            low_stock_alert=bool(stock_val is not None and stock_val <= thresh),
            out_of_stock=bool(stock_val is not None and stock_val <= 0.0),
            message="Dose was already confirmed as taken.",
        )

    with mongo_manager.transaction_session() as session:
        updated_log = db.medication_logs.find_one_and_update(
            {
                "_id": existing["_id"],
                "user_id": user_id,
                "status": {"$ne": "Cancelled"},
                "stock_deducted": False,
            },
            {
                "$set": {
                    "status": "Taken",
                    "taken_at": now,
                    "snoozed_until": None,
                    "stock_deducted": True,
                    "notes": notes,
                    "updated_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )

        if updated_log is None:
            latest = get_log_or_404(db, user_id, log_id)
            med = db.medicines.find_one({"_id": latest["medicine_id"], "user_id": user_id}, session=session)
            stock_val = float(med.get("stock", 0.0)) if med else None
            thresh = float(med.get("low_stock_threshold", 0.0)) if med else 0.0
            enriched = _enrich_logs(db, user_id, [latest])[0]
            return DoseActionResponse(
                log=enriched,
                stock_remaining=stock_val,
                low_stock_alert=bool(stock_val is not None and stock_val <= thresh),
                out_of_stock=bool(stock_val is not None and stock_val <= 0.0),
                message="Dose was already confirmed as taken.",
            )

        stock_remaining, low_alert, out_of_stock = deduct_stock_for_confirmed_dose(
            db,
            user_id=user_id,
            medicine_id=updated_log["medicine_id"],
            medication_log_id=updated_log["_id"],
            quantity_per_dose=float(updated_log.get("quantity_per_dose", 1.0)),
            session=session,
        )

    enriched = _enrich_logs(db, user_id, [updated_log])[0]
    msg = "Dose marked as taken."
    if out_of_stock:
        msg = "Dose marked as taken. Warning: Medicine is now out of stock!"
    elif low_alert:
        msg = "Dose marked as taken. Low-stock refill reminder triggered."

    return DoseActionResponse(
        log=enriched,
        stock_remaining=stock_remaining,
        low_stock_alert=low_alert,
        out_of_stock=out_of_stock,
        message=msg,
    )


def snooze_dose(
    db: Database,
    user_id: ObjectId,
    log_id: str,
    payload: SnoozeDoseRequest,
    now_utc: datetime | None = None,
) -> DoseActionResponse:
    now = ensure_utc(now_utc) if now_utc else utc_now()
    existing = get_log_or_404(db, user_id, log_id)
    if existing["status"] in {"Taken", "Skipped", "Missed", "Cancelled"}:
        raise ConflictError(f"Cannot snooze a dose with status '{existing['status']}'.")

    snoozed_until = now + timedelta(minutes=payload.snooze_minutes)
    updates: dict[str, Any] = {
        "status": "Snoozed",
        "snoozed_until": snoozed_until,
        "last_notified_at": now,
        "updated_at": now,
    }
    if payload.notes.strip():
        updates["notes"] = payload.notes.strip()

    updated = db.medication_logs.find_one_and_update(
        {"_id": existing["_id"], "user_id": user_id},
        {"$set": updates, "$inc": {"snooze_count": 1}},
        return_document=ReturnDocument.AFTER,
    )
    assert updated is not None
    enriched = _enrich_logs(db, user_id, [updated])[0]
    return DoseActionResponse(
        log=enriched,
        message=f"Reminder snoozed for {payload.snooze_minutes} minutes.",
    )


def skip_dose(
    db: Database,
    user_id: ObjectId,
    log_id: str,
    payload: DoseActionRequest | None = None,
    now_utc: datetime | None = None,
) -> DoseActionResponse:
    now = ensure_utc(now_utc) if now_utc else utc_now()
    existing = get_log_or_404(db, user_id, log_id)
    if existing["status"] in {"Taken", "Cancelled"}:
        raise ConflictError(f"Cannot skip a dose with status '{existing['status']}'.")

    notes = payload.notes.strip() if payload and payload.notes else existing.get("notes", "")
    updated = db.medication_logs.find_one_and_update(
        {"_id": existing["_id"], "user_id": user_id},
        {
            "$set": {
                "status": "Skipped",
                "snoozed_until": None,
                "notes": notes,
                "updated_at": now,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    assert updated is not None
    enriched = _enrich_logs(db, user_id, [updated])[0]
    return DoseActionResponse(log=enriched, message="Dose marked as skipped.")


def dismiss_reminder(
    db: Database,
    user_id: ObjectId,
    log_id: str,
    now_utc: datetime | None = None,
) -> DoseActionResponse:
    """Record dismissal timestamp without marking the dose as taken."""
    now = ensure_utc(now_utc) if now_utc else utc_now()
    existing = get_log_or_404(db, user_id, log_id)
    updated = db.medication_logs.find_one_and_update(
        {"_id": existing["_id"], "user_id": user_id},
        {"$set": {"last_notified_at": now, "updated_at": now}},
        return_document=ReturnDocument.AFTER,
    )
    assert updated is not None
    enriched = _enrich_logs(db, user_id, [updated])[0]
    return DoseActionResponse(log=enriched, message="Reminder notification dismissed.")


def query_medication_history(
    db: Database,
    user_id: ObjectId,
    *,
    patient_id: str | None = None,
    medicine_name: str | None = None,
    status: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    search: str | None = None,
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedHistoryResponse:
    pid = to_object_id(patient_id, "patient_id") if patient_id else None
    refresh_dose_statuses(db, user_id, pid)

    query: dict[str, Any] = {"user_id": user_id}
    if pid is not None:
        query["patient_id"] = pid
    if status and status != "All":
        query["status"] = status
    if medicine_name and medicine_name.strip():
        query["medicine_name"] = {"$regex": medicine_name.strip(), "$options": "i"}
    if search and search.strip():
        pattern = {"$regex": search.strip(), "$options": "i"}
        query["$or"] = [
            {"medicine_name": pattern},
            {"dosage": pattern},
            {"notes": pattern},
        ]
    if start_date or end_date:
        date_filter: dict[str, str] = {}
        if start_date:
            date_filter["$gte"] = start_date.isoformat()
        if end_date:
            date_filter["$lte"] = end_date.isoformat()
        query["local_date"] = date_filter

    total = db.medication_logs.count_documents(query)
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    direction = 1 if sort_order == "asc" else -1

    docs = list(
        db.medication_logs.find(query)
        .sort("scheduled_at", direction)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return PaginatedHistoryResponse(
        items=_enrich_logs(db, user_id, docs),
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )

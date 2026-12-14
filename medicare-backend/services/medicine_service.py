"""Medicine CRUD, archiving, and schedule synchronization."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo.database import Database

from database import serialize_doc, to_object_id
from models.medicine import MedicineCreateRequest, MedicineResponse, MedicineUpdateRequest
from services.patient_service import NotFoundError, get_patient_doc_or_404
from services.scheduler_service import generate_logs_for_medicine, reconcile_medicine_schedule
from services.stock_service import compute_estimated_remaining_days, record_stock_transaction
from utils.date_utils import ensure_utc, parse_iso_date, patient_today, utc_now
from utils.validators import validate_date_range


def _to_medicine_response(doc: dict[str, Any]) -> MedicineResponse:
    s = serialize_doc(doc)
    assert s is not None
    stock = max(0.0, float(doc.get("stock", 0.0)))
    threshold = float(doc.get("low_stock_threshold", 0.0))
    s["is_low_stock"] = stock <= threshold
    s["is_out_of_stock"] = stock <= 0.0
    s["estimated_remaining_days"] = compute_estimated_remaining_days(doc)
    return MedicineResponse(**s)


def list_medicines(
    db: Database,
    user_id: ObjectId,
    *,
    patient_id: str | None = None,
    include_archived: bool = False,
    search: str | None = None,
) -> list[MedicineResponse]:
    query: dict[str, Any] = {"user_id": user_id}
    if patient_id:
        query["patient_id"] = to_object_id(patient_id, "patient_id")
    if not include_archived:
        query["active"] = True
    if search and search.strip():
        pattern = {"$regex": search.strip(), "$options": "i"}
        query["$or"] = [{"name": pattern}, {"category": pattern}, {"doctor_name": pattern}]

    docs = list(db.medicines.find(query).sort([("active", -1), ("name", 1)]))
    return [_to_medicine_response(doc) for doc in docs]


def get_medicine(db: Database, user_id: ObjectId, medicine_id: str) -> MedicineResponse:
    mid = to_object_id(medicine_id, "medicine_id")
    doc = db.medicines.find_one({"_id": mid, "user_id": user_id})
    if not doc:
        raise NotFoundError("Medicine not found.")
    return _to_medicine_response(doc)


def create_medicine(
    db: Database,
    user_id: ObjectId,
    payload: MedicineCreateRequest,
    now_utc: datetime | None = None,
) -> MedicineResponse:
    patient = get_patient_doc_or_404(db, user_id, payload.patient_id)
    now = ensure_utc(now_utc) if now_utc else utc_now()

    doc = {
        "user_id": user_id,
        "patient_id": patient["_id"],
        "name": payload.name,
        "category": payload.category.strip(),
        "medicine_type": payload.medicine_type,
        "dosage": payload.dosage,
        "quantity_per_dose": round(float(payload.quantity_per_dose), 3),
        "instructions": payload.instructions.strip(),
        "frequency": payload.frequency,
        "schedule": payload.schedule,
        "weekdays": payload.weekdays,
        "interval_days": payload.interval_days,
        "start_date": payload.start_date.isoformat(),
        "end_date": payload.end_date.isoformat() if payload.end_date else None,
        "doctor_name": payload.doctor_name.strip(),
        "stock": round(float(payload.stock), 3),
        "stock_unit": payload.stock_unit,
        "low_stock_threshold": round(float(payload.low_stock_threshold), 3),
        "notes": payload.notes.strip(),
        "active": True,
        "created_at": now,
        "updated_at": now,
    }
    res = db.medicines.insert_one(doc)
    doc["_id"] = res.inserted_id

    if doc["stock"] > 0:
        record_stock_transaction(
            db,
            user_id=user_id,
            patient_id=patient["_id"],
            medicine_id=doc["_id"],
            medication_log_id=None,
            transaction_type="Initial",
            quantity=doc["stock"],
            previous_stock=0.0,
            remaining_stock=doc["stock"],
            notes="Initial stock recorded on medicine creation",
        )

    tz_name = patient.get("timezone", "Asia/Kolkata")
    today_local = patient_today(tz_name, now)
    gen_start = max(today_local, payload.start_date)
    generate_logs_for_medicine(
        db,
        doc,
        patient,
        gen_start,
        today_local + timedelta(days=7),
        now_utc=now,
        skip_expired_on_create=True,
    )
    return _to_medicine_response(doc)


def update_medicine(
    db: Database,
    user_id: ObjectId,
    medicine_id: str,
    payload: MedicineUpdateRequest,
    now_utc: datetime | None = None,
) -> MedicineResponse:
    mid = to_object_id(medicine_id, "medicine_id")
    existing = db.medicines.find_one({"_id": mid, "user_id": user_id})
    if not existing:
        raise NotFoundError("Medicine not found.")
    patient = get_patient_doc_or_404(db, user_id, existing["patient_id"])
    now = ensure_utc(now_utc) if now_utc else utc_now()

    raw = payload.model_dump(exclude_unset=True)
    clear_end = raw.pop("clear_end_date", False)
    updates: dict[str, Any] = {}

    for key, value in raw.items():
        if key in {"start_date", "end_date"}:
            updates[key] = value.isoformat() if value is not None else None
        elif isinstance(value, str):
            updates[key] = value.strip()
        elif key in {"quantity_per_dose", "stock", "low_stock_threshold"} and value is not None:
            updates[key] = round(float(value), 3)
        else:
            updates[key] = value

    if clear_end:
        updates["end_date"] = None

    new_start = parse_iso_date(updates.get("start_date", existing["start_date"]))
    new_end_raw = updates["end_date"] if "end_date" in updates else existing.get("end_date")
    new_end = parse_iso_date(new_end_raw) if new_end_raw else None
    validate_date_range(new_start, new_end)

    updates["updated_at"] = now
    db.medicines.update_one({"_id": mid, "user_id": user_id}, {"$set": updates})
    existing.update(updates)

    reconcile_medicine_schedule(db, existing, patient, horizon_days=7, now_utc=now)
    return _to_medicine_response(existing)


def archive_medicine(
    db: Database,
    user_id: ObjectId,
    medicine_id: str,
    now_utc: datetime | None = None,
) -> MedicineResponse:
    """Archive a medicine, cancelling future Upcoming doses while preserving history."""
    mid = to_object_id(medicine_id, "medicine_id")
    existing = db.medicines.find_one({"_id": mid, "user_id": user_id})
    if not existing:
        raise NotFoundError("Medicine not found.")
    patient = get_patient_doc_or_404(db, user_id, existing["patient_id"])
    now = ensure_utc(now_utc) if now_utc else utc_now()

    db.medicines.update_one(
        {"_id": mid, "user_id": user_id},
        {"$set": {"active": False, "updated_at": now}},
    )
    existing["active"] = False
    existing["updated_at"] = now
    reconcile_medicine_schedule(db, existing, patient, now_utc=now)
    return _to_medicine_response(existing)

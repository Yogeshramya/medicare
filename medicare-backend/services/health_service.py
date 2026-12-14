"""Manual health records service with CSV export (no medical diagnosis/recommendations)."""

from __future__ import annotations

import csv
import io
from typing import Any

from bson import ObjectId
from pymongo.database import Database

from database import serialize_doc, to_object_id
from models.health_record import HealthRecordCreateRequest, HealthRecordResponse
from services.patient_service import NotFoundError, get_patient_doc_or_404
from utils.date_utils import ensure_utc, utc_now


def _to_health_response(doc: dict[str, Any]) -> HealthRecordResponse:
    s = serialize_doc(doc)
    assert s is not None
    return HealthRecordResponse(**s)


def create_health_record(
    db: Database,
    user_id: ObjectId,
    payload: HealthRecordCreateRequest,
) -> HealthRecordResponse:
    patient = get_patient_doc_or_404(db, user_id, payload.patient_id)
    recorded_at = ensure_utc(payload.recorded_at) if payload.recorded_at else utc_now()
    doc = {
        "user_id": user_id,
        "patient_id": patient["_id"],
        "record_type": payload.record_type,
        "values": payload.values,
        "unit": payload.unit.strip(),
        "notes": payload.notes.strip(),
        "recorded_at": recorded_at,
    }
    res = db.health_records.insert_one(doc)
    doc["_id"] = res.inserted_id
    return _to_health_response(doc)


def list_health_records(
    db: Database,
    user_id: ObjectId,
    *,
    patient_id: str | None = None,
    record_type: str | None = None,
    limit: int = 200,
) -> list[HealthRecordResponse]:
    query: dict[str, Any] = {"user_id": user_id}
    if patient_id:
        query["patient_id"] = to_object_id(patient_id, "patient_id")
    if record_type and record_type != "All":
        query["record_type"] = record_type

    docs = list(db.health_records.find(query).sort("recorded_at", -1).limit(min(limit, 500)))
    return [_to_health_response(doc) for doc in docs]


def delete_health_record(db: Database, user_id: ObjectId, record_id: str) -> None:
    rid = to_object_id(record_id, "record_id")
    res = db.health_records.delete_one({"_id": rid, "user_id": user_id})
    if res.deleted_count == 0:
        raise NotFoundError("Health record not found.")


def export_health_records_csv(
    db: Database,
    user_id: ObjectId,
    patient_id: str | None = None,
) -> bytes:
    records = list_health_records(db, user_id, patient_id=patient_id, limit=500)
    patients = {
        str(p["_id"]): p["name"]
        for p in db.patients.find({"user_id": user_id}, {"name": 1})
    }

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Recorded At (UTC)", "Patient Name", "Record Type", "Values", "Unit", "Notes"])
    for rec in records:
        if rec.record_type == "Blood Pressure":
            val_text = f"{rec.values.get('systolic')}/{rec.values.get('diastolic')}"
        elif rec.record_type == "Doctor Appointment":
            val_text = f"{rec.values.get('appointment_date', '')} {rec.values.get('doctor_name', '')}".strip()
        else:
            val_text = str(rec.values.get("value", ""))
        writer.writerow(
            [
                rec.recorded_at.isoformat(),
                patients.get(rec.patient_id, "Patient"),
                rec.record_type,
                val_text,
                rec.unit,
                rec.notes,
            ]
        )
    return output.getvalue().encode("utf-8-sig")

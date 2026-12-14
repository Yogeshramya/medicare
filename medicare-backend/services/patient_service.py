"""Family patient profile management with strict user ownership isolation."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pymongo.database import Database

from database import serialize_doc, to_object_id
from models.patient import PatientCreateRequest, PatientResponse, PatientUpdateRequest
from utils.date_utils import utc_now


class NotFoundError(Exception):
    """Raised when a requested resource does not exist or belongs to another user."""


class ConflictError(Exception):
    """Raised when an operation violates business constraints."""


def _serialize_patient(doc: dict[str, Any]) -> PatientResponse:
    s = serialize_doc(doc)
    assert s is not None
    return PatientResponse(**s)


def get_patient_doc_or_404(db: Database, user_id: ObjectId, patient_id: str | ObjectId) -> dict[str, Any]:
    """Fetch a patient strictly scoped to the authenticated user."""
    pid = to_object_id(patient_id, "patient_id")
    doc = db.patients.find_one({"_id": pid, "user_id": user_id})
    if not doc:
        raise NotFoundError("Patient profile not found.")
    return doc


def list_patients(db: Database, user_id: ObjectId) -> list[PatientResponse]:
    docs = list(db.patients.find({"user_id": user_id}).sort("created_at", 1))
    return [_serialize_patient(doc) for doc in docs]


def create_patient(db: Database, user_id: ObjectId, payload: PatientCreateRequest) -> PatientResponse:
    now = utc_now()
    doc = {
        "user_id": user_id,
        "name": payload.name,
        "date_of_birth": payload.date_of_birth.isoformat() if payload.date_of_birth else None,
        "relationship": payload.relationship,
        "photo_base64": payload.photo_base64,
        "medical_notes": payload.medical_notes.strip(),
        "emergency_contact_name": payload.emergency_contact_name.strip(),
        "emergency_contact_number": payload.emergency_contact_number.strip(),
        "language": payload.language,
        "timezone": payload.timezone,
        "created_at": now,
    }
    res = db.patients.insert_one(doc)
    doc["_id"] = res.inserted_id
    return _serialize_patient(doc)


def update_patient(
    db: Database,
    user_id: ObjectId,
    patient_id: str,
    payload: PatientUpdateRequest,
) -> PatientResponse:
    existing = get_patient_doc_or_404(db, user_id, patient_id)
    updates: dict[str, Any] = {}
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if key == "date_of_birth":
            updates[key] = value.isoformat() if value else None
        elif isinstance(value, str):
            updates[key] = value.strip()
        else:
            updates[key] = value

    if updates:
        db.patients.update_one({"_id": existing["_id"], "user_id": user_id}, {"$set": updates})
        existing.update(updates)
    return _serialize_patient(existing)


def delete_patient(db: Database, user_id: ObjectId, patient_id: str) -> None:
    existing = get_patient_doc_or_404(db, user_id, patient_id)
    total_patients = db.patients.count_documents({"user_id": user_id})
    if total_patients <= 1:
        raise ConflictError("At least one patient profile is required.")

    pid = existing["_id"]
    db.health_records.delete_many({"user_id": user_id, "patient_id": pid})
    db.stock_transactions.delete_many({"user_id": user_id, "patient_id": pid})
    db.medication_logs.delete_many({"user_id": user_id, "patient_id": pid})
    db.medicines.delete_many({"user_id": user_id, "patient_id": pid})
    db.patients.delete_one({"_id": pid, "user_id": user_id})

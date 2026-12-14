"""User preferences and personal data export service."""

from __future__ import annotations

import json
from typing import Any

from bson import ObjectId
from pymongo.database import Database

from config import get_settings
from database import serialize_doc
from models.settings import SettingsResponse, SettingsUpdateRequest
from utils.validators import validate_timezone_name


def get_user_settings(db: Database, user_id: ObjectId) -> SettingsResponse:
    doc = db.settings.find_one({"user_id": user_id})
    if not doc:
        cfg = get_settings()
        doc = {
            "user_id": user_id,
            "theme": "Light",
            "language": cfg.default_language,
            "voice_enabled": True,
            "sound_enabled": True,
            "notification_enabled": True,
            "volume": 80,
            "speech_rate": 0.9,
            "snooze_minutes": 5,
            "notification_grace_minutes": 15,
            "timezone": cfg.app_timezone,
        }
        res = db.settings.insert_one(doc)
        doc["_id"] = res.inserted_id
    s = serialize_doc(doc)
    assert s is not None
    return SettingsResponse(**s)


def update_user_settings(db: Database, user_id: ObjectId, payload: SettingsUpdateRequest) -> SettingsResponse:
    current = get_user_settings(db, user_id)
    raw = payload.model_dump(exclude_unset=True)
    if "timezone" in raw and raw["timezone"] is not None:
        raw["timezone"] = validate_timezone_name(raw["timezone"])

    if raw:
        db.settings.update_one({"user_id": user_id}, {"$set": raw}, upsert=True)
    return get_user_settings(db, user_id) if raw else current


def export_personal_data_json(db: Database, user_id: ObjectId) -> bytes:
    """Export all user-owned MediCare records (excluding password_hash) as JSON."""
    user = db.users.find_one({"_id": user_id}, {"password_hash": 0})
    patients = [serialize_doc(d) for d in db.patients.find({"user_id": user_id})]
    medicines = [serialize_doc(d) for d in db.medicines.find({"user_id": user_id})]
    logs = [serialize_doc(d) for d in db.medication_logs.find({"user_id": user_id})]
    stock_tx = [serialize_doc(d) for d in db.stock_transactions.find({"user_id": user_id})]
    health = [serialize_doc(d) for d in db.health_records.find({"user_id": user_id})]
    settings = serialize_doc(db.settings.find_one({"user_id": user_id}))

    bundle: dict[str, Any] = {
        "user": serialize_doc(user),
        "settings": settings,
        "patients": patients,
        "medicines": medicines,
        "medication_logs": logs,
        "stock_transactions": stock_tx,
        "health_records": health,
    }
    return json.dumps(bundle, default=str, indent=2).encode("utf-8")

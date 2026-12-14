"""Authentication, session, and account lifecycle service."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from config import get_settings
from database import serialize_doc, to_object_id
from models.user import (
    AuthResponse,
    ChangePasswordRequest,
    DeleteAccountRequest,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from utils.date_utils import utc_now
from utils.logger import get_logger
from utils.security import create_access_token, hash_password, verify_password

logger = get_logger(__name__)


class AuthError(Exception):
    """Domain authentication error carrying HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _to_user_response(doc: dict[str, Any]) -> UserResponse:
    s = serialize_doc(doc)
    assert s is not None
    return UserResponse(**s)


def register_user(db: Database, payload: UserRegisterRequest) -> AuthResponse:
    """Register a new user, default 'Self' patient profile, and default settings."""
    now = utc_now()
    user_doc = {
        "full_name": payload.full_name,
        "email": payload.email,
        "phone": payload.phone,
        "password_hash": hash_password(payload.password),
        "created_at": now,
        "updated_at": now,
        "is_active": True,
    }
    try:
        res = db.users.insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise AuthError("An account with this email address already exists.", status_code=409) from exc

    user_id = res.inserted_id
    user_doc["_id"] = user_id
    cfg = get_settings()

    # Create default Self patient profile
    patient_doc = {
        "user_id": user_id,
        "name": payload.full_name,
        "date_of_birth": None,
        "relationship": "Self",
        "photo_base64": None,
        "medical_notes": "",
        "emergency_contact_name": "",
        "emergency_contact_number": payload.phone,
        "language": cfg.default_language,
        "timezone": cfg.app_timezone,
        "created_at": now,
    }
    patient_res = db.patients.insert_one(patient_doc)

    # Create default user settings
    db.settings.insert_one(
        {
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
    )

    token, expires_at = create_access_token(str(user_id), payload.email)
    logger.info("Registered new user id=%s", user_id)
    return AuthResponse(
        access_token=token,
        expires_at=expires_at,
        user=_to_user_response(user_doc),
        default_patient_id=str(patient_res.inserted_id),
    )


def login_user(db: Database, payload: UserLoginRequest) -> AuthResponse:
    """Validate credentials and issue a signed JWT session token."""
    user_doc = db.users.find_one({"email": payload.email})
    if not user_doc or not verify_password(payload.password, user_doc.get("password_hash", "")):
        raise AuthError("Invalid email address or password.", status_code=401)
    if not user_doc.get("is_active", True):
        raise AuthError("This account is inactive.", status_code=403)

    first_patient = db.patients.find_one({"user_id": user_doc["_id"]}, sort=[("created_at", 1)])
    token, expires_at = create_access_token(str(user_doc["_id"]), user_doc["email"])
    logger.info("User logged in id=%s", user_doc["_id"])
    return AuthResponse(
        access_token=token,
        expires_at=expires_at,
        user=_to_user_response(user_doc),
        default_patient_id=str(first_patient["_id"]) if first_patient else None,
    )


def get_user_by_id(db: Database, user_id: str | ObjectId) -> UserResponse:
    oid = to_object_id(user_id, "user_id")
    doc = db.users.find_one({"_id": oid, "is_active": True})
    if not doc:
        raise AuthError("User account not found.", status_code=401)
    return _to_user_response(doc)


def change_password(db: Database, user_id: ObjectId, payload: ChangePasswordRequest) -> None:
    user_doc = db.users.find_one({"_id": user_id})
    if not user_doc:
        raise AuthError("User account not found.", status_code=404)
    if not verify_password(payload.current_password, user_doc.get("password_hash", "")):
        raise AuthError("Current password is incorrect.", status_code=400)
    if payload.current_password == payload.new_password:
        raise AuthError("New password must differ from current password.", status_code=400)

    db.users.update_one(
        {"_id": user_id},
        {"$set": {"password_hash": hash_password(payload.new_password), "updated_at": utc_now()}},
    )
    logger.info("User password changed id=%s", user_id)


def delete_account(db: Database, user_id: ObjectId, payload: DeleteAccountRequest) -> None:
    """Permanently delete the user account and all isolated user data."""
    user_doc = db.users.find_one({"_id": user_id})
    if not user_doc:
        raise AuthError("User account not found.", status_code=404)
    if not verify_password(payload.password, user_doc.get("password_hash", "")):
        raise AuthError("Password verification failed. Account was not deleted.", status_code=401)

    db.health_records.delete_many({"user_id": user_id})
    db.stock_transactions.delete_many({"user_id": user_id})
    db.medication_logs.delete_many({"user_id": user_id})
    db.medicines.delete_many({"user_id": user_id})
    db.patients.delete_many({"user_id": user_id})
    db.settings.delete_many({"user_id": user_id})
    db.users.delete_one({"_id": user_id})
    logger.info("Deleted user account and associated data id=%s", user_id)

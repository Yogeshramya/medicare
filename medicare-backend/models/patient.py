"""Patient profile schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from utils.validators import validate_timezone_name


class PatientCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    date_of_birth: date | None = None
    relationship: str = Field(default="Self", min_length=1, max_length=40)
    photo_base64: str | None = Field(default=None, max_length=500_000)
    medical_notes: str = Field(default="", max_length=2000)
    emergency_contact_name: str = Field(default="", max_length=100)
    emergency_contact_number: str = Field(default="", max_length=30)
    language: str = Field(default="en")
    timezone: str = Field(default="Asia/Kolkata")

    @field_validator("name", "relationship")
    @classmethod
    def clean_required(cls, v: str) -> str:
        val = v.strip()
        if not val:
            raise ValueError("Field cannot be empty.")
        return val

    @field_validator("language")
    @classmethod
    def check_language(cls, v: str) -> str:
        if v not in {"en", "ta"}:
            raise ValueError("Preferred language must be 'en' or 'ta'.")
        return v

    @field_validator("timezone")
    @classmethod
    def check_tz(cls, v: str) -> str:
        return validate_timezone_name(v)


class PatientUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    date_of_birth: date | None = None
    relationship: str | None = Field(default=None, min_length=1, max_length=40)
    photo_base64: str | None = Field(default=None, max_length=500_000)
    medical_notes: str | None = Field(default=None, max_length=2000)
    emergency_contact_name: str | None = Field(default=None, max_length=100)
    emergency_contact_number: str | None = Field(default=None, max_length=30)
    language: str | None = None
    timezone: str | None = None

    @field_validator("language")
    @classmethod
    def check_language(cls, v: str | None) -> str | None:
        if v is not None and v not in {"en", "ta"}:
            raise ValueError("Preferred language must be 'en' or 'ta'.")
        return v

    @field_validator("timezone")
    @classmethod
    def check_tz(cls, v: str | None) -> str | None:
        return validate_timezone_name(v) if v is not None else None


class PatientResponse(BaseModel):
    id: str
    user_id: str
    name: str
    date_of_birth: str | None = None
    relationship: str
    photo_base64: str | None = None
    medical_notes: str
    emergency_contact_name: str
    emergency_contact_number: str
    language: str
    timezone: str
    created_at: datetime

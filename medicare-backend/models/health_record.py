"""Health record schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from utils.validators import HEALTH_RECORD_TYPES


class HealthRecordCreateRequest(BaseModel):
    patient_id: str
    record_type: str
    values: dict[str, Any]
    unit: str = Field(default="", max_length=30)
    notes: str = Field(default="", max_length=1000)
    recorded_at: datetime | None = None

    @field_validator("record_type")
    @classmethod
    def check_record_type(cls, v: str) -> str:
        if v not in HEALTH_RECORD_TYPES:
            raise ValueError(f"record_type must be one of {sorted(HEALTH_RECORD_TYPES)}")
        return v

    @model_validator(mode="after")
    def validate_values_by_type(self) -> "HealthRecordCreateRequest":
        rt = self.record_type
        vals = self.values

        def _num(key: str, min_v: float, max_v: float) -> float:
            if key not in vals:
                raise ValueError(f"Missing '{key}' for {rt}.")
            try:
                num = float(vals[key])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"'{key}' must be a valid number.") from exc
            if not (min_v <= num <= max_v):
                raise ValueError(f"'{key}' must be between {min_v} and {max_v}.")
            return num

        if rt == "Blood Pressure":
            sys_v = _num("systolic", 40, 300)
            dia_v = _num("diastolic", 20, 200)
            if dia_v >= sys_v:
                raise ValueError("Diastolic blood pressure must be lower than systolic blood pressure.")
            self.unit = self.unit or "mmHg"
        elif rt == "Blood Sugar":
            _num("value", 10, 1200)
            self.unit = self.unit or "mg/dL"
        elif rt == "Body Temperature":
            _num("value", 25, 115)
            self.unit = self.unit or "°F"
        elif rt == "Body Weight":
            _num("value", 0.5, 500)
            self.unit = self.unit or "kg"
        elif rt == "Heart Rate":
            _num("value", 20, 300)
            self.unit = self.unit or "bpm"
        elif rt == "Doctor Appointment":
            appt = str(vals.get("appointment_date", "")).strip()
            if not appt:
                raise ValueError("Missing 'appointment_date' for Doctor Appointment.")
            self.unit = self.unit or "date"

        return self


class HealthRecordResponse(BaseModel):
    id: str
    user_id: str
    patient_id: str
    record_type: str
    values: dict[str, Any]
    unit: str
    notes: str
    recorded_at: datetime

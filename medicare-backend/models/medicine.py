"""Medicine management schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from utils.validators import (
    FREQUENCIES,
    INSTRUCTION_OPTIONS,
    MEDICINE_TYPES,
    validate_date_range,
    validate_schedule_times,
    validate_weekdays,
)


class MedicineCreateRequest(BaseModel):
    patient_id: str
    name: str = Field(..., min_length=1, max_length=120)
    category: str = Field(default="", max_length=80)
    medicine_type: str = Field(default="Tablet")
    dosage: str = Field(..., min_length=1, max_length=100)
    quantity_per_dose: float = Field(default=1.0, gt=0, le=1000)
    instructions: str = Field(default="As prescribed", max_length=200)
    frequency: str = Field(default="Once daily")
    schedule: list[str] = Field(..., min_length=1, max_length=12)
    weekdays: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    interval_days: int = Field(default=1, ge=1, le=365)
    start_date: date
    end_date: date | None = None
    doctor_name: str = Field(default="", max_length=100)
    stock: float = Field(default=0.0, ge=0, le=100_000)
    stock_unit: str = Field(default="tablet", min_length=1, max_length=30)
    low_stock_threshold: float = Field(default=5.0, ge=0, le=10_000)
    notes: str = Field(default="", max_length=1000)

    @field_validator("name", "dosage", "stock_unit")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        val = v.strip()
        if not val:
            raise ValueError("Field cannot be empty.")
        return val

    @field_validator("medicine_type")
    @classmethod
    def check_type(cls, v: str) -> str:
        if v not in MEDICINE_TYPES:
            raise ValueError(f"medicine_type must be one of {sorted(MEDICINE_TYPES)}")
        return v

    @field_validator("frequency")
    @classmethod
    def check_frequency(cls, v: str) -> str:
        if v not in FREQUENCIES:
            raise ValueError(f"frequency must be one of {sorted(FREQUENCIES)}")
        return v

    @field_validator("instructions")
    @classmethod
    def check_instructions(cls, v: str) -> str:
        val = v.strip()
        if not val:
            return "As prescribed"
        # Allow either canonical option or custom prescription text
        if val not in INSTRUCTION_OPTIONS and len(val) < 2:
            raise ValueError("Prescription instructions must be descriptive.")
        return val

    @field_validator("schedule")
    @classmethod
    def check_schedule(cls, v: list[str]) -> list[str]:
        return validate_schedule_times(v)

    @field_validator("weekdays")
    @classmethod
    def check_weekdays(cls, v: list[int]) -> list[int]:
        return validate_weekdays(v)

    @model_validator(mode="after")
    def validate_dates_and_frequency(self) -> "MedicineCreateRequest":
        validate_date_range(self.start_date, self.end_date)
        return self


class MedicineUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    medicine_type: str | None = None
    dosage: str | None = Field(default=None, min_length=1, max_length=100)
    quantity_per_dose: float | None = Field(default=None, gt=0, le=1000)
    instructions: str | None = Field(default=None, max_length=200)
    frequency: str | None = None
    schedule: list[str] | None = Field(default=None, min_length=1, max_length=12)
    weekdays: list[int] | None = None
    interval_days: int | None = Field(default=None, ge=1, le=365)
    start_date: date | None = None
    end_date: date | None = None
    clear_end_date: bool = False
    doctor_name: str | None = Field(default=None, max_length=100)
    stock: float | None = Field(default=None, ge=0, le=100_000)
    stock_unit: str | None = Field(default=None, min_length=1, max_length=30)
    low_stock_threshold: float | None = Field(default=None, ge=0, le=10_000)
    notes: str | None = Field(default=None, max_length=1000)
    active: bool | None = None

    @field_validator("medicine_type")
    @classmethod
    def check_type(cls, v: str | None) -> str | None:
        if v is not None and v not in MEDICINE_TYPES:
            raise ValueError(f"medicine_type must be one of {sorted(MEDICINE_TYPES)}")
        return v

    @field_validator("frequency")
    @classmethod
    def check_frequency(cls, v: str | None) -> str | None:
        if v is not None and v not in FREQUENCIES:
            raise ValueError(f"frequency must be one of {sorted(FREQUENCIES)}")
        return v

    @field_validator("schedule")
    @classmethod
    def check_schedule(cls, v: list[str] | None) -> list[str] | None:
        return validate_schedule_times(v) if v is not None else None

    @field_validator("weekdays")
    @classmethod
    def check_weekdays(cls, v: list[int] | None) -> list[int] | None:
        return validate_weekdays(v) if v is not None else None


class MedicineResponse(BaseModel):
    id: str
    user_id: str
    patient_id: str
    name: str
    category: str
    medicine_type: str
    dosage: str
    quantity_per_dose: float
    instructions: str
    frequency: str
    schedule: list[str]
    weekdays: list[int]
    interval_days: int
    start_date: str
    end_date: str | None = None
    doctor_name: str
    stock: float
    stock_unit: str
    low_stock_threshold: float
    notes: str
    active: bool
    is_low_stock: bool = False
    is_out_of_stock: bool = False
    estimated_remaining_days: float | None = None
    created_at: datetime
    updated_at: datetime

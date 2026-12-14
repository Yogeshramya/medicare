"""Input validation helpers for MediCare backend."""

from __future__ import annotations

import re
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^\+?[0-9\-\s()]{7,20}$")
TIME_HHMM_REGEX = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

MEDICINE_TYPES = {
    "Tablet",
    "Capsule",
    "Syrup",
    "Injection",
    "Drops",
    "Inhaler",
    "Other",
}

FREQUENCIES = {
    "Once daily",
    "Twice daily",
    "Three times daily",
    "Four times daily",
    "Selected weekdays",
    "Custom recurring schedule",
}

INSTRUCTION_OPTIONS = {
    "Before food",
    "After food",
    "With food",
    "As prescribed",
    "Custom",
}

DOSE_STATUSES = {
    "Upcoming",
    "Due",
    "Snoozed",
    "Overdue",
    "Taken",
    "Skipped",
    "Missed",
    "Cancelled",
}

HEALTH_RECORD_TYPES = {
    "Blood Pressure",
    "Blood Sugar",
    "Body Temperature",
    "Body Weight",
    "Heart Rate",
    "Doctor Appointment",
}


def validate_email(email: str) -> str:
    cleaned = email.strip().lower()
    if not EMAIL_REGEX.match(cleaned):
        raise ValueError("Please enter a valid email address.")
    return cleaned


def validate_phone(phone: str) -> str:
    cleaned = phone.strip()
    if not cleaned:
        raise ValueError("Mobile number is required.")
    if not PHONE_REGEX.match(cleaned):
        raise ValueError("Please enter a valid mobile number (7-20 digits).")
    return cleaned


def validate_password_strength(password: str) -> None:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise ValueError("Password must contain at least one letter and one number.")


def validate_timezone_name(tz_name: str) -> str:
    cleaned = tz_name.strip()
    try:
        ZoneInfo(cleaned)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unsupported timezone: {cleaned}") from exc
    return cleaned


def validate_schedule_times(times: list[str]) -> list[str]:
    if not times:
        raise ValueError("At least one scheduled time (HH:MM) is required.")
    normalized: list[str] = []
    seen: set[str] = set()
    for raw in times:
        val = raw.strip()
        if not TIME_HHMM_REGEX.match(val):
            raise ValueError(f"Invalid time '{val}'. Expected 24-hour HH:MM format.")
        if val not in seen:
            seen.add(val)
            normalized.append(val)
    return sorted(normalized)


def validate_weekdays(weekdays: list[int]) -> list[int]:
    if not weekdays:
        raise ValueError("At least one weekday (0=Monday .. 6=Sunday) is required.")
    unique_days = sorted(set(weekdays))
    for day in unique_days:
        if day < 0 or day > 6:
            raise ValueError("Weekdays must be integers from 0 (Monday) to 6 (Sunday).")
    return unique_days


def validate_date_range(start_date: date, end_date: date | None) -> None:
    if end_date is not None and end_date < start_date:
        raise ValueError("End date cannot be earlier than start date.")

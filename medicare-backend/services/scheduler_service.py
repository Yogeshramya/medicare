"""Deterministic medication schedule generation and status transitions."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from utils.date_utils import (
    ensure_utc,
    local_date_time_to_utc,
    parse_iso_date,
    patient_today,
    tracking_period_close_utc,
    utc_now,
    utc_to_local,
)


def _date_matches_medicine_recurrence(target_date: date, medicine: dict[str, Any]) -> bool:
    med_start = parse_iso_date(medicine["start_date"])
    if target_date < med_start:
        return False
    if medicine.get("end_date"):
        med_end = parse_iso_date(medicine["end_date"])
        if target_date > med_end:
            return False

    freq = medicine.get("frequency", "Once daily")
    weekdays = set(medicine.get("weekdays", [0, 1, 2, 3, 4, 5, 6]))
    interval_days = max(1, int(medicine.get("interval_days", 1)))

    if freq == "Selected weekdays":
        return target_date.weekday() in weekdays
    if freq == "Custom recurring schedule":
        days_since_start = (target_date - med_start).days
        return (days_since_start % interval_days == 0) and (target_date.weekday() in weekdays)
    return True


def _get_user_grace_minutes(db: Database, user_id: ObjectId) -> int:
    settings_doc = db.settings.find_one({"user_id": user_id})
    if settings_doc and "notification_grace_minutes" in settings_doc:
        return int(settings_doc["notification_grace_minutes"])
    return 15


def generate_logs_for_medicine(
    db: Database,
    medicine: dict[str, Any],
    patient: dict[str, Any],
    start_date: date,
    end_date: date,
    *,
    now_utc: datetime | None = None,
    grace_minutes: int | None = None,
    skip_expired_on_create: bool = False,
) -> int:
    """Generate deterministic, duplicate-free scheduled medication logs for [start_date, end_date]."""
    if not medicine.get("active", True):
        return 0

    now = ensure_utc(now_utc) if now_utc else utc_now()
    tz_name = patient.get("timezone", "Asia/Kolkata")
    grace = grace_minutes if grace_minutes is not None else _get_user_grace_minutes(db, medicine["user_id"])
    times: list[str] = medicine.get("schedule", [])
    if not times:
        return 0

    med_start = parse_iso_date(medicine["start_date"])
    effective_start = max(start_date, med_start)
    effective_end = end_date
    if medicine.get("end_date"):
        effective_end = min(effective_end, parse_iso_date(medicine["end_date"]))

    if effective_end < effective_start:
        return 0

    inserted = 0
    cursor_date = effective_start
    while cursor_date <= effective_end:
        if _date_matches_medicine_recurrence(cursor_date, medicine):
            for hhmm in times:
                scheduled_at = local_date_time_to_utc(cursor_date, hhmm, tz_name)
                if skip_expired_on_create and scheduled_at < now - timedelta(minutes=grace):
                    continue

                if scheduled_at > now:
                    initial_status = "Upcoming"
                elif now <= scheduled_at + timedelta(minutes=grace):
                    initial_status = "Due"
                elif now < tracking_period_close_utc(scheduled_at, tz_name, grace):
                    initial_status = "Overdue"
                else:
                    initial_status = "Missed"

                log_doc = {
                    "user_id": medicine["user_id"],
                    "patient_id": medicine["patient_id"],
                    "medicine_id": medicine["_id"],
                    "medicine_name": medicine["name"],
                    "medicine_type": medicine.get("medicine_type", "Tablet"),
                    "dosage": medicine["dosage"],
                    "quantity_per_dose": float(medicine.get("quantity_per_dose", 1.0)),
                    "instructions": medicine.get("instructions", "As prescribed"),
                    "scheduled_at": scheduled_at,
                    "local_date": cursor_date.isoformat(),
                    "local_time": hhmm,
                    "timezone": tz_name,
                    "taken_at": None,
                    "status": initial_status,
                    "snoozed_until": None,
                    "snooze_count": 0,
                    "last_notified_at": None,
                    "stock_deducted": False,
                    "notes": "",
                    "created_at": now,
                    "updated_at": now,
                }
                try:
                    res = db.medication_logs.update_one(
                        {"medicine_id": medicine["_id"], "scheduled_at": scheduled_at},
                        {"$setOnInsert": log_doc},
                        upsert=True,
                    )
                    if res.upserted_id is not None:
                        inserted += 1
                except DuplicateKeyError:
                    # Safe concurrent idempotency guard
                    pass

        cursor_date += timedelta(days=1)

    return inserted


def ensure_upcoming_logs_for_user(
    db: Database,
    user_id: ObjectId,
    patient_id: ObjectId | None = None,
    horizon_days: int = 7,
    now_utc: datetime | None = None,
) -> int:
    """Ensure active medicines have scheduled logs generated from today through horizon_days."""
    now = ensure_utc(now_utc) if now_utc else utc_now()
    grace = _get_user_grace_minutes(db, user_id)

    patient_query: dict[str, Any] = {"user_id": user_id}
    if patient_id is not None:
        patient_query["_id"] = patient_id
    patients = {p["_id"]: p for p in db.patients.find(patient_query)}
    if not patients:
        return 0

    med_query: dict[str, Any] = {
        "user_id": user_id,
        "active": True,
        "patient_id": {"$in": list(patients.keys())},
    }
    medicines = list(db.medicines.find(med_query))
    total_inserted = 0

    for med in medicines:
        patient = patients.get(med["patient_id"])
        if not patient:
            continue
        tz_name = patient.get("timezone", "Asia/Kolkata")
        today_local = patient_today(tz_name, now)
        total_inserted += generate_logs_for_medicine(
            db,
            med,
            patient,
            today_local,
            today_local + timedelta(days=horizon_days),
            now_utc=now,
            grace_minutes=grace,
        )
    return total_inserted


def refresh_dose_statuses(
    db: Database,
    user_id: ObjectId,
    patient_id: ObjectId | None = None,
    now_utc: datetime | None = None,
) -> int:
    """Transition active non-terminal dose logs (Upcoming/Due/Snoozed/Overdue) accurately."""
    now = ensure_utc(now_utc) if now_utc else utc_now()
    grace = _get_user_grace_minutes(db, user_id)
    grace_delta = timedelta(minutes=grace)

    query: dict[str, Any] = {
        "user_id": user_id,
        "status": {"$in": ["Upcoming", "Due", "Snoozed", "Overdue"]},
    }
    if patient_id is not None:
        query["patient_id"] = patient_id

    logs = list(db.medication_logs.find(query))
    updated_count = 0

    for log in logs:
        current_status = log["status"]
        sched_at = ensure_utc(log["scheduled_at"])
        tz_name = log.get("timezone", "Asia/Kolkata")
        close_at = tracking_period_close_utc(sched_at, tz_name, grace)

        new_status = current_status
        extra_updates: dict[str, Any] = {}

        if current_status == "Upcoming":
            if now >= sched_at:
                if now >= close_at:
                    new_status = "Missed"
                elif now <= sched_at + grace_delta:
                    new_status = "Due"
                else:
                    new_status = "Overdue"
        elif current_status == "Due":
            if now >= close_at:
                new_status = "Missed"
            elif now > sched_at + grace_delta:
                new_status = "Overdue"
        elif current_status == "Snoozed":
            snooze_until = ensure_utc(log["snoozed_until"]) if log.get("snoozed_until") else sched_at
            if now >= snooze_until:
                if now >= close_at:
                    new_status = "Missed"
                elif now <= snooze_until + grace_delta:
                    new_status = "Due"
                    extra_updates["snoozed_until"] = None
                else:
                    new_status = "Overdue"
                    extra_updates["snoozed_until"] = None
        elif current_status == "Overdue":
            if now >= close_at:
                new_status = "Missed"

        if new_status != current_status or extra_updates:
            set_fields = {"status": new_status, "updated_at": now, **extra_updates}
            res = db.medication_logs.update_one(
                {"_id": log["_id"], "status": current_status},
                {"$set": set_fields},
            )
            if res.modified_count:
                updated_count += 1

    return updated_count


def reconcile_medicine_schedule(
    db: Database,
    medicine: dict[str, Any],
    patient: dict[str, Any],
    *,
    horizon_days: int = 7,
    now_utc: datetime | None = None,
) -> None:
    """Cancel invalid future Upcoming logs and generate updated future schedule without altering history."""
    now = ensure_utc(now_utc) if now_utc else utc_now()
    tz_name = patient.get("timezone", "Asia/Kolkata")
    is_active = bool(medicine.get("active", True))

    future_upcoming = list(
        db.medication_logs.find(
            {
                "medicine_id": medicine["_id"],
                "user_id": medicine["user_id"],
                "status": "Upcoming",
                "scheduled_at": {"$gt": now},
            }
        )
    )

    valid_times = set(medicine.get("schedule", []))
    for log in future_upcoming:
        local_dt = utc_to_local(ensure_utc(log["scheduled_at"]), tz_name)
        local_d = local_dt.date()
        local_t = local_dt.strftime("%H:%M")

        should_keep = (
            is_active
            and local_t in valid_times
            and _date_matches_medicine_recurrence(local_d, medicine)
        )
        if not should_keep:
            db.medication_logs.update_one(
                {"_id": log["_id"], "status": "Upcoming"},
                {"$set": {"status": "Cancelled", "updated_at": now}},
            )
        else:
            # Refresh displayed medicine metadata on untouched future Upcoming logs
            db.medication_logs.update_one(
                {"_id": log["_id"], "status": "Upcoming"},
                {
                    "$set": {
                        "medicine_name": medicine["name"],
                        "medicine_type": medicine.get("medicine_type", "Tablet"),
                        "dosage": medicine["dosage"],
                        "quantity_per_dose": float(medicine.get("quantity_per_dose", 1.0)),
                        "instructions": medicine.get("instructions", "As prescribed"),
                        "updated_at": now,
                    }
                },
            )

    if is_active:
        today_local = patient_today(tz_name, now)
        generate_logs_for_medicine(
            db,
            medicine,
            patient,
            today_local,
            today_local + timedelta(days=horizon_days),
            now_utc=now,
            skip_expired_on_create=True,
        )

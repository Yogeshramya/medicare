"""Timezone-safe date and UTC conversion utilities."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize a naive or aware datetime to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_zone(tz_name: str | None, fallback: str = "Asia/Kolkata") -> ZoneInfo:
    """Return a valid ZoneInfo object, falling back safely."""
    candidate = tz_name or fallback
    try:
        return ZoneInfo(candidate)
    except ZoneInfoNotFoundError:
        return ZoneInfo(fallback)


def local_date_time_to_utc(local_d: date, hhmm: str, tz_name: str) -> datetime:
    """Convert a patient's local date and HH:MM string to a UTC datetime."""
    hour, minute = (int(part) for part in hhmm.split(":"))
    zone = get_zone(tz_name)
    local_dt = datetime.combine(local_d, time(hour=hour, minute=minute), tzinfo=zone)
    return local_dt.astimezone(timezone.utc)


def utc_to_local(dt: datetime, tz_name: str) -> datetime:
    """Convert a UTC datetime into the patient's local ZoneInfo datetime."""
    zone = get_zone(tz_name)
    return ensure_utc(dt).astimezone(zone)


def patient_today(tz_name: str, now_utc: datetime | None = None) -> date:
    """Return today's calendar date in the patient's timezone."""
    ref = ensure_utc(now_utc) if now_utc else utc_now()
    return utc_to_local(ref, tz_name).date()


def local_day_bounds_utc(target_date: date, tz_name: str) -> tuple[datetime, datetime]:
    """Return [start_utc, end_utc) for a local calendar day in tz_name."""
    zone = get_zone(tz_name)
    start_local = datetime.combine(target_date, time.min, tzinfo=zone)
    end_local = datetime.combine(target_date + timedelta(days=1), time.min, tzinfo=zone)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


def tracking_period_close_utc(scheduled_at: datetime, tz_name: str, grace_minutes: int) -> datetime:
    """Compute when a scheduled dose's tracking period closes.

    The tracking period closes at the end of the scheduled local calendar day
    or at `scheduled_at + max(grace_minutes, 60)` minutes — whichever is later —
    so late-evening doses (e.g., 23:45) still get their full grace window
    before transitioning from Overdue to Missed after midnight.
    """
    sched_utc = ensure_utc(scheduled_at)
    local_sched = utc_to_local(sched_utc, tz_name)
    zone = get_zone(tz_name)
    end_of_day_local = datetime.combine(local_sched.date() + timedelta(days=1), time.min, tzinfo=zone)
    end_of_day_utc = end_of_day_local.astimezone(timezone.utc)
    min_close_utc = sched_utc + timedelta(minutes=max(grace_minutes, 60))
    return max(end_of_day_utc, min_close_utc)


def parse_iso_date(value: str) -> date:
    """Parse YYYY-MM-DD date string strictly."""
    return date.fromisoformat(value.strip())

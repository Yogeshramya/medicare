"""Reminder actions, snooze persistence, restart recovery, and overdue sleep recovery tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from bson import ObjectId

from models.medication_log import SnoozeDoseRequest
from models.medicine import MedicineCreateRequest
from models.user import UserRegisterRequest
from services import auth_service, medicine_service, reminder_service


def test_snooze_persistence_and_restart_recovery(db) -> None:
    auth = auth_service.register_user(
        db,
        UserRegisterRequest(
            full_name="Reminder User",
            email="rem@example.com",
            phone="+919876543210",
            password="SecurePass1",
            confirm_password="SecurePass1",
        ),
    )
    uid = ObjectId(auth.user.id)
    pid = auth.default_patient_id
    assert pid is not None

    # 08:00 IST == 02:30 UTC
    t_before = datetime(2026, 12, 14, 2, 25, tzinfo=timezone.utc)
    med = medicine_service.create_medicine(
        db,
        uid,
        MedicineCreateRequest(
            patient_id=pid,
            name="Thyroxine",
            dosage="1 tab",
            quantity_per_dose=1,
            frequency="Once daily",
            schedule=["08:00"],
            start_date=date(2026, 12, 14),
            end_date=date(2026, 12, 14),
            stock=15,
        ),
        now_utc=t_before,
    )
    log = db.medication_logs.find_one({"medicine_id": ObjectId(med.id)})
    assert log is not None

    # Becomes Due at 02:32 UTC
    t_due = datetime(2026, 12, 14, 2, 32, tzinfo=timezone.utc)
    due_list = reminder_service.get_due_reminders_now(db, uid, now_utc=t_due)
    assert len(due_list) == 1
    assert due_list[0].status == "Due"

    # Snooze for 10 minutes
    snooze_res = reminder_service.snooze_dose(
        db, uid, str(log["_id"]), SnoozeDoseRequest(snooze_minutes=10), now_utc=t_due
    )
    assert snooze_res.log.status == "Snoozed"
    assert snooze_res.log.snooze_count == 1

    # App restarts 5 mins later -> still Snoozed, restored in active_reminders
    t_mid = t_due + timedelta(minutes=5)
    assert reminder_service.get_due_reminders_now(db, uid, now_utc=t_mid) == []
    active = reminder_service.get_active_reminders(db, uid, now_utc=t_mid)
    assert any(a.id == str(log["_id"]) and a.status == "Snoozed" for a in active)

    # At snooze end (t_due + 10 min) -> Due again!
    t_retrigger = t_due + timedelta(minutes=10)
    retriggered = reminder_service.get_due_reminders_now(db, uid, now_utc=t_retrigger)
    assert len(retriggered) == 1
    assert retriggered[0].status == "Due"

    # Dismiss never marks medicine as taken!
    dismiss_res = reminder_service.dismiss_reminder(db, uid, str(log["_id"]), now_utc=t_retrigger)
    assert dismiss_res.log.status != "Taken"

    # Simulate resume after sleep 45 mins later -> Overdue detected
    t_after_sleep = t_retrigger + timedelta(minutes=45)
    overdue_list = reminder_service.get_due_reminders_now(db, uid, now_utc=t_after_sleep)
    assert len(overdue_list) == 1
    assert overdue_list[0].status == "Overdue"

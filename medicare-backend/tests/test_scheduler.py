"""Deterministic schedule generation, weekday rules, timezones, and midnight transition tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from bson import ObjectId

from models.medicine import MedicineCreateRequest
from models.patient import PatientCreateRequest
from models.user import UserRegisterRequest
from services import auth_service, medicine_service, patient_service
from services.scheduler_service import generate_logs_for_medicine, refresh_dose_statuses


def test_multiple_daily_same_time_and_no_duplicates(db) -> None:
    auth = auth_service.register_user(
        db,
        UserRegisterRequest(
            full_name="Sam",
            email="sched@example.com",
            phone="+919876543210",
            password="SecurePass1",
            confirm_password="SecurePass1",
        ),
    )
    uid = ObjectId(auth.user.id)
    pid = auth.default_patient_id
    assert pid is not None
    now = datetime(2026, 12, 14, 1, 0, tzinfo=timezone.utc)  # 06:30 IST
    today = date(2026, 12, 14)

    med_a = medicine_service.create_medicine(
        db,
        uid,
        MedicineCreateRequest(
            patient_id=pid,
            name="Med A",
            dosage="1 tab",
            quantity_per_dose=1,
            frequency="Twice daily",
            schedule=["08:00", "20:00"],
            start_date=today,
            end_date=today + timedelta(days=2),
            stock=20,
        ),
        now_utc=now,
    )
    med_b = medicine_service.create_medicine(
        db,
        uid,
        MedicineCreateRequest(
            patient_id=pid,
            name="Med B",
            dosage="1 cap",
            medicine_type="Capsule",
            quantity_per_dose=1,
            frequency="Once daily",
            schedule=["08:00"],  # Same time as Med A!
            start_date=today,
            end_date=today + timedelta(days=2),
            stock=10,
        ),
        now_utc=now,
    )

    patient_doc = db.patients.find_one({"_id": ObjectId(pid)})
    med_a_doc = db.medicines.find_one({"_id": ObjectId(med_a.id)})
    # Run generation twice -> duplicate count must remain 0
    second_insert = generate_logs_for_medicine(
        db, med_a_doc, patient_doc, today, today + timedelta(days=2), now_utc=now
    )
    assert second_insert == 0
    assert db.medication_logs.count_documents({"medicine_id": ObjectId(med_a.id)}) == 6
    assert db.medication_logs.count_documents({"medicine_id": ObjectId(med_b.id)}) == 3
    assert db.medication_logs.count_documents({"user_id": uid, "local_date": "2026-12-14", "local_time": "08:00"}) == 2


def test_selected_weekdays_and_start_end_dates(db) -> None:
    auth = auth_service.register_user(
        db,
        UserRegisterRequest(
            full_name="Week User",
            email="week@example.com",
            phone="+919876543210",
            password="SecurePass1",
            confirm_password="SecurePass1",
        ),
    )
    uid = ObjectId(auth.user.id)
    pid = auth.default_patient_id
    assert pid is not None
    # 2026-12-14 is Monday (weekday=0)
    now = datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)
    start_d = date(2026, 12, 14)
    end_d = date(2026, 12, 20)

    # Monday (0), Wednesday (2), Friday (4) only
    med = medicine_service.create_medicine(
        db,
        uid,
        MedicineCreateRequest(
            patient_id=pid,
            name="Vitamin D",
            dosage="1 tab",
            quantity_per_dose=1,
            frequency="Selected weekdays",
            schedule=["09:00"],
            weekdays=[0, 2, 4],
            start_date=start_d,
            end_date=end_d,
            stock=12,
        ),
        now_utc=now,
    )
    logs = list(db.medication_logs.find({"medicine_id": ObjectId(med.id)}).sort("local_date", 1))
    dates = [l["local_date"] for l in logs]
    assert dates == ["2026-12-14", "2026-12-16", "2026-12-18"]


def test_timezone_conversion_and_midnight_missed_detection(db) -> None:
    auth = auth_service.register_user(
        db,
        UserRegisterRequest(
            full_name="TZ User",
            email="tz@example.com",
            phone="+919876543210",
            password="SecurePass1",
            confirm_password="SecurePass1",
        ),
    )
    uid = ObjectId(auth.user.id)
    ny_patient = patient_service.create_patient(
        db,
        uid,
        PatientCreateRequest(name="Grandpa", relationship="Grandfather", timezone="America/New_York"),
    )

    # 2026-12-14 08:00 America/New_York (UTC-5 in Dec) == 13:00 UTC
    now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
    med = medicine_service.create_medicine(
        db,
        uid,
        MedicineCreateRequest(
            patient_id=ny_patient.id,
            name="Heart Pill",
            dosage="1 tab",
            quantity_per_dose=1,
            frequency="Once daily",
            schedule=["08:00"],
            start_date=date(2026, 12, 14),
            end_date=date(2026, 12, 14),
            stock=10,
        ),
        now_utc=now,
    )
    log = db.medication_logs.find_one({"medicine_id": ObjectId(med.id)})
    assert log is not None
    assert log["scheduled_at"].replace(tzinfo=timezone.utc) == datetime(2026, 12, 14, 13, 0, tzinfo=timezone.utc)
    assert log["status"] == "Upcoming"

    # At 13:05 UTC (08:05 EST) -> Due
    refresh_dose_statuses(db, uid, now_utc=datetime(2026, 12, 14, 13, 5, tzinfo=timezone.utc))
    assert db.medication_logs.find_one({"_id": log["_id"]})["status"] == "Due"

    # At 13:20 UTC (08:20 EST, after 15 min grace) -> Overdue
    refresh_dose_statuses(db, uid, now_utc=datetime(2026, 12, 14, 13, 20, tzinfo=timezone.utc))
    assert db.medication_logs.find_one({"_id": log["_id"]})["status"] == "Overdue"

    # After midnight EST (2026-12-15 00:05 EST == 2026-12-15 05:05 UTC) -> Missed!
    refresh_dose_statuses(db, uid, now_utc=datetime(2026, 12, 15, 5, 5, tzinfo=timezone.utc))
    assert db.medication_logs.find_one({"_id": log["_id"]})["status"] == "Missed"

"""Explicit development-only seed script.

Never runs automatically in production. Creates sample family profiles, medicines,
health records, and realistic past adherence logs for local manual testing.
"""

from __future__ import annotations

import os
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import get_settings
from database import mongo_manager
from models.health_record import HealthRecordCreateRequest
from models.medicine import MedicineCreateRequest
from models.patient import PatientCreateRequest
from models.user import UserRegisterRequest
from services import auth_service, health_service, medicine_service, patient_service, reminder_service
from services.scheduler_service import generate_logs_for_medicine
from utils.date_utils import patient_today, utc_now


def run_seed() -> None:
    cfg = get_settings()
    cfg.validate_required_for_runtime()
    db = mongo_manager.connect()

    demo_email = os.environ.get("SEED_USER_EMAIL", "demo@medicare.local")
    demo_password = os.environ.get("SEED_USER_PASSWORD", "MediCare123")

    if db.users.find_one({"email": demo_email}):
        print(f"Seed user '{demo_email}' already exists. Skipping duplicate seed.")
        return

    auth = auth_service.register_user(
        db,
        UserRegisterRequest(
            full_name="Arjun Kumar",
            email=demo_email,
            phone="+919876543210",
            password=demo_password,
            confirm_password=demo_password,
        ),
    )
    user_id = db.users.find_one({"email": demo_email})["_id"]

    mother = patient_service.create_patient(
        db,
        user_id,
        PatientCreateRequest(
            name="Lakshmi Devi",
            relationship="Mother",
            medical_notes="Morning & evening blood pressure prescriptions",
            emergency_contact_name="Arjun Kumar",
            emergency_contact_number="+919876543210",
            language="ta",
            timezone="Asia/Kolkata",
        ),
    )

    now = utc_now()
    today = patient_today("Asia/Kolkata", now)

    med_1 = medicine_service.create_medicine(
        db,
        user_id,
        MedicineCreateRequest(
            patient_id=mother.id,
            name="Amlodipine 5mg",
            category="Blood Pressure",
            medicine_type="Tablet",
            dosage="1 tablet",
            quantity_per_dose=1,
            instructions="After food",
            frequency="Once daily",
            schedule=["08:00"],
            start_date=today - timedelta(days=5),
            doctor_name="Dr. Ramesh",
            stock=30,
            stock_unit="tablet",
            low_stock_threshold=5,
        ),
        now_utc=now,
    )

    med_2 = medicine_service.create_medicine(
        db,
        user_id,
        MedicineCreateRequest(
            patient_id=mother.id,
            name="Metformin 500mg",
            category="Diabetes",
            medicine_type="Tablet",
            dosage="1 tablet",
            quantity_per_dose=1,
            instructions="With food",
            frequency="Twice daily",
            schedule=["08:00", "20:00"],
            start_date=today - timedelta(days=5),
            doctor_name="Dr. Ramesh",
            stock=6,
            stock_unit="tablet",
            low_stock_threshold=5,
        ),
        now_utc=now,
    )

    # Generate past 4 days for realistic chart visualization
    mother_doc = db.patients.find_one({"_id": patient_service.to_object_id(mother.id)})
    for med_id_str in (med_1.id, med_2.id):
        med_doc = db.medicines.find_one({"_id": patient_service.to_object_id(med_id_str)})
        generate_logs_for_medicine(
            db,
            med_doc,
            mother_doc,
            today - timedelta(days=4),
            today - timedelta(days=1),
            now_utc=now,
        )

    # Mark most past logs as Taken so charts look realistic
    past_logs = list(
        db.medication_logs.find(
            {"user_id": user_id, "local_date": {"$lt": today.isoformat()}}
        ).sort("scheduled_at", 1)
    )
    for idx, log in enumerate(past_logs):
        if idx % 5 == 0:
            reminder_service.skip_dose(db, user_id, str(log["_id"]), now_utc=now)
        else:
            reminder_service.mark_dose_taken(db, user_id, str(log["_id"]), now_utc=now)

    health_service.create_health_record(
        db,
        user_id,
        HealthRecordCreateRequest(
            patient_id=mother.id,
            record_type="Blood Pressure",
            values={"systolic": 124, "diastolic": 80},
            unit="mmHg",
            notes="Morning resting check",
        ),
    )
    health_service.create_health_record(
        db,
        user_id,
        HealthRecordCreateRequest(
            patient_id=mother.id,
            record_type="Blood Sugar",
            values={"value": 112},
            unit="mg/dL",
            notes="Fasting glucose",
        ),
    )

    print(f"Seeded MediCare dev account: email={demo_email}, default_patient_id={auth.default_patient_id}")
    mongo_manager.close()


if __name__ == "__main__":
    run_seed()

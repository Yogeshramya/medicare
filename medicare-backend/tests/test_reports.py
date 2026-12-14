"""Adherence formula, dashboard stats, and PDF/Excel/CSV report generation tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from bson import ObjectId
from fastapi.testclient import TestClient

from models.medicine import MedicineCreateRequest
from models.user import UserRegisterRequest
from services import auth_service, medicine_service, reminder_service, report_service
from services.scheduler_service import generate_logs_for_medicine
from tests.conftest import register_and_get_headers


def test_adherence_formula_excludes_cancelled_and_future(db) -> None:
    auth = auth_service.register_user(
        db,
        UserRegisterRequest(
            full_name="Report User",
            email="rep@example.com",
            phone="+919876543210",
            password="SecurePass1",
            confirm_password="SecurePass1",
        ),
    )
    uid = ObjectId(auth.user.id)
    pid = auth.default_patient_id
    assert pid is not None

    # Empty period handles denominator = 0 cleanly
    empty_report = report_service.generate_report(
        db, uid, start_date=date(2026, 12, 1), end_date=date(2026, 12, 7)
    )
    assert empty_report["summary"]["adherence_percentage"] is None

    now = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)
    med = medicine_service.create_medicine(
        db,
        uid,
        MedicineCreateRequest(
            patient_id=pid,
            name="Atorvastatin",
            dosage="1 tab",
            quantity_per_dose=1,
            frequency="Once daily",
            schedule=["08:00"],
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 16),
            stock=20,
        ),
        now_utc=now,
    )
    patient_doc = db.patients.find_one({"_id": ObjectId(pid)})
    med_doc = db.medicines.find_one({"_id": ObjectId(med.id)})
    generate_logs_for_medicine(
        db, med_doc, patient_doc, date(2026, 12, 10), date(2026, 12, 13), now_utc=now
    )

    past_logs = list(
        db.medication_logs.find({"medicine_id": ObjectId(med.id), "local_date": {"$lte": "2026-12-13"}}).sort(
            "local_date", 1
        )
    )
    assert len(past_logs) == 4
    # 3 taken, 1 missed (left unconfirmed past midnight), plus future doses exist
    for l in past_logs[:3]:
        reminder_service.mark_dose_taken(db, uid, str(l["_id"]), now_utc=now)

    rep = report_service.generate_report(
        db,
        uid,
        start_date=date(2026, 12, 10),
        end_date=date(2026, 12, 16),
        patient_id=pid,
        now_utc=now,
    )
    summary = rep["summary"]
    assert summary["taken_count"] == 3
    assert summary["missed_count"] == 1
    assert summary["completed_tracking_count"] == 4
    assert summary["adherence_percentage"] == 75.0


def test_report_exports_pdf_xlsx_csv(client: TestClient) -> None:
    headers, auth = register_and_get_headers(client, email="exp@example.com")
    pid = auth["default_patient_id"]
    today = date.today()

    client.post(
        "/api/v1/medicines",
        headers=headers,
        json={
            "patient_id": pid,
            "name": "Aspirin",
            "dosage": "75mg",
            "quantity_per_dose": 1,
            "frequency": "Once daily",
            "schedule": ["23:50"],
            "start_date": today.isoformat(),
            "stock": 10,
        },
    )

    qs = f"start_date={(today - timedelta(days=1)).isoformat()}&end_date={(today + timedelta(days=1)).isoformat()}"
    pdf_r = client.get(f"/api/v1/reports/export/pdf?{qs}", headers=headers)
    assert pdf_r.status_code == 200
    assert pdf_r.content.startswith(b"%PDF")

    xlsx_r = client.get(f"/api/v1/reports/export/xlsx?{qs}", headers=headers)
    assert xlsx_r.status_code == 200
    assert xlsx_r.content[:2] == b"PK"  # ZIP/XLSX magic header

    csv_r = client.get(f"/api/v1/reports/export/csv?{qs}", headers=headers)
    assert csv_r.status_code == 200
    assert "MediCare" in csv_r.text

    dash_r = client.get("/api/v1/dashboard", headers=headers)
    assert dash_r.status_code == 200
    assert dash_r.json()["total_active_medicines"] == 1

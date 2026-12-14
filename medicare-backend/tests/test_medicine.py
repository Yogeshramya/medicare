"""Medicine CRUD, validation, archiving, and history preservation tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient

from tests.conftest import register_and_get_headers


def test_create_edit_and_archive_medicine_preserves_history(client: TestClient, db) -> None:
    headers, auth_data = register_and_get_headers(client)
    pid = auth_data["default_patient_id"]
    today = date.today()

    # Create medicine with future times today/tomorrow
    create_resp = client.post(
        "/api/v1/medicines",
        headers=headers,
        json={
            "patient_id": pid,
            "name": "Paracetamol 500mg",
            "category": "Fever",
            "medicine_type": "Tablet",
            "dosage": "1 tablet",
            "quantity_per_dose": 1,
            "instructions": "After food",
            "frequency": "Twice daily",
            "schedule": ["09:00", "21:00"],
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=5)).isoformat(),
            "doctor_name": "Dr. Priya",
            "stock": 20,
            "stock_unit": "tablet",
            "low_stock_threshold": 4,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    med = create_resp.json()
    mid = med["id"]
    assert med["stock"] == 20

    # Insert a historical Taken log manually to confirm edits/archiving preserve history
    from database import to_object_id

    uid = db.users.find_one({})["_id"]
    db.medication_logs.insert_one(
        {
            "user_id": uid,
            "patient_id": to_object_id(pid),
            "medicine_id": to_object_id(mid),
            "medicine_name": "Paracetamol 500mg",
            "medicine_type": "Tablet",
            "dosage": "1 tablet",
            "quantity_per_dose": 1.0,
            "instructions": "After food",
            "scheduled_at": datetime.now(timezone.utc) - timedelta(days=2),
            "local_date": (today - timedelta(days=2)).isoformat(),
            "local_time": "09:00",
            "timezone": "Asia/Kolkata",
            "taken_at": datetime.now(timezone.utc) - timedelta(days=2),
            "status": "Taken",
            "snoozed_until": None,
            "snooze_count": 0,
            "last_notified_at": None,
            "stock_deducted": True,
            "notes": "Historical dose",
            "created_at": datetime.now(timezone.utc) - timedelta(days=2),
            "updated_at": datetime.now(timezone.utc) - timedelta(days=2),
        }
    )

    # Edit schedule to remove 21:00 and change dosage
    edit_resp = client.put(
        f"/api/v1/medicines/{mid}",
        headers=headers,
        json={"schedule": ["09:00"], "dosage": "1/2 tablet"},
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["dosage"] == "1/2 tablet"

    # Historical Taken log must remain untouched
    taken_logs = list(db.medication_logs.find({"medicine_id": to_object_id(mid), "status": "Taken"}))
    assert len(taken_logs) == 1
    assert taken_logs[0]["dosage"] == "1 tablet"

    # Future 21:00 slots cancelled
    cancelled_21 = list(
        db.medication_logs.find({"medicine_id": to_object_id(mid), "local_time": "21:00", "status": "Cancelled"})
    )
    assert len(cancelled_21) >= 1

    # Archive medicine -> cancels remaining future Upcoming logs, preserves Taken history
    arch_resp = client.post(f"/api/v1/medicines/{mid}/archive", headers=headers)
    assert arch_resp.status_code == 200
    assert arch_resp.json()["active"] is False
    assert db.medication_logs.count_documents({"medicine_id": to_object_id(mid), "status": "Upcoming"}) == 0
    assert db.medication_logs.count_documents({"medicine_id": to_object_id(mid), "status": "Taken"}) == 1


def test_invalid_medicine_inputs_rejected(client: TestClient) -> None:
    headers, auth_data = register_and_get_headers(client)
    pid = auth_data["default_patient_id"]
    today = date.today()

    # End date before start date
    bad_dates = client.post(
        "/api/v1/medicines",
        headers=headers,
        json={
            "patient_id": pid,
            "name": "Drug X",
            "medicine_type": "Tablet",
            "dosage": "1 tablet",
            "quantity_per_dose": 1,
            "frequency": "Once daily",
            "schedule": ["08:00"],
            "start_date": today.isoformat(),
            "end_date": (today - timedelta(days=1)).isoformat(),
            "stock": 10,
        },
    )
    assert bad_dates.status_code == 422

    # Invalid schedule time format
    bad_time = client.post(
        "/api/v1/medicines",
        headers=headers,
        json={
            "patient_id": pid,
            "name": "Drug Y",
            "medicine_type": "Tablet",
            "dosage": "1 tablet",
            "quantity_per_dose": 1,
            "frequency": "Once daily",
            "schedule": ["25:99"],
            "start_date": today.isoformat(),
            "stock": 10,
        },
    )
    assert bad_time.status_code == 422

    # Negative stock rejected
    neg_stock = client.post(
        "/api/v1/medicines",
        headers=headers,
        json={
            "patient_id": pid,
            "name": "Drug Z",
            "medicine_type": "Tablet",
            "dosage": "1 tablet",
            "quantity_per_dose": 1,
            "frequency": "Once daily",
            "schedule": ["08:00"],
            "start_date": today.isoformat(),
            "stock": -5,
        },
    )
    assert neg_stock.status_code == 422

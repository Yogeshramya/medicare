"""Patient profile, health record validation, and strict user isolation tests."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from tests.conftest import register_and_get_headers


def test_user_data_isolation_across_endpoints(client: TestClient) -> None:
    headers_a, auth_a = register_and_get_headers(client, email="usera@example.com")
    headers_b, auth_b = register_and_get_headers(client, email="userb@example.com")
    pid_a = auth_a["default_patient_id"]

    # User A creates a medicine and a health record
    med_resp = client.post(
        "/api/v1/medicines",
        headers=headers_a,
        json={
            "patient_id": pid_a,
            "name": "User A Private Med",
            "dosage": "1 tablet",
            "quantity_per_dose": 1,
            "frequency": "Once daily",
            "schedule": ["09:00"],
            "start_date": date.today().isoformat(),
            "stock": 10,
        },
    )
    assert med_resp.status_code == 201
    med_a_id = med_resp.json()["id"]

    hr_resp = client.post(
        "/api/v1/health-records",
        headers=headers_a,
        json={
            "patient_id": pid_a,
            "record_type": "Blood Pressure",
            "values": {"systolic": 120, "diastolic": 80},
        },
    )
    assert hr_resp.status_code == 201
    hr_a_id = hr_resp.json()["id"]

    # User B cannot see or mutate User A's medicine, patient, health records, or stock
    assert client.get(f"/api/v1/medicines/{med_a_id}", headers=headers_b).status_code == 404
    assert client.post(f"/api/v1/medicines/{med_a_id}/archive", headers=headers_b).status_code == 404
    assert client.post(f"/api/v1/stock/{med_a_id}/refill", headers=headers_b, json={"quantity": 5}).status_code == 404
    assert client.delete(f"/api/v1/health-records/{hr_a_id}", headers=headers_b).status_code == 404
    assert client.get("/api/v1/medicines", headers=headers_b).json() == []
    assert len(client.get("/api/v1/patients", headers=headers_b).json()) == 1


def test_health_record_validation_and_csv_export(client: TestClient) -> None:
    headers, auth = register_and_get_headers(client, email="health@example.com")
    pid = auth["default_patient_id"]

    # Invalid BP (diastolic >= systolic) rejected
    bad_bp = client.post(
        "/api/v1/health-records",
        headers=headers,
        json={
            "patient_id": pid,
            "record_type": "Blood Pressure",
            "values": {"systolic": 80, "diastolic": 120},
        },
    )
    assert bad_bp.status_code == 422

    # Valid blood sugar + CSV export
    good_sugar = client.post(
        "/api/v1/health-records",
        headers=headers,
        json={
            "patient_id": pid,
            "record_type": "Blood Sugar",
            "values": {"value": 105},
            "notes": "Fasting",
        },
    )
    assert good_sugar.status_code == 201
    csv_resp = client.get("/api/v1/health-records/export/csv", headers=headers)
    assert csv_resp.status_code == 200
    assert "Blood Sugar" in csv_resp.text
    assert "105" in csv_resp.text

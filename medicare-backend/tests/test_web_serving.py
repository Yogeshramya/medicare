"""Web asset serving, locale JSON validation, and end-to-end API flow tests."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from tests.conftest import register_and_get_headers

WEB_ROOT = Path(__file__).resolve().parents[2] / "medicare-web"


def test_web_index_and_static_assets_served(client: TestClient) -> None:
    idx = client.get("/")
    assert idx.status_code == 200
    assert "MediCare" in idx.text
    assert "/src/app.js" in idx.text

    for path in (
        "/manifest.webmanifest",
        "/sw.js",
        "/src/styles/main.css",
        "/src/app.js",
        "/src/locales/en.json",
        "/src/locales/ta.json",
        "/src/services/api.js",
        "/src/services/voice.js",
        "/src/services/reminders.js",
        "/src/components/charts.js",
        "/src/components/layout.js",
        "/src/pages/dashboard.js",
        "/src/pages/settings.js",
    ):
        resp = client.get(path)
        assert resp.status_code == 200, f"Failed serving {path}: {resp.status_code}"


def test_locale_files_valid_and_complete() -> None:
    en = json.loads((WEB_ROOT / "src" / "locales" / "en.json").read_text(encoding="utf-8"))
    ta = json.loads((WEB_ROOT / "src" / "locales" / "ta.json").read_text(encoding="utf-8"))

    for section in ("nav", "auth", "dashboard", "actions", "status", "safety"):
        assert section in en
        assert section in ta
        assert set(en[section].keys()) == set(ta[section].keys()), f"Mismatch in locale section '{section}'"


def test_end_to_end_website_api_workflow(client: TestClient) -> None:
    headers, _ = register_and_get_headers(client, email="web_e2e@example.com")
    today = date.today()

    # Add a second family patient
    pat_resp = client.post(
        "/api/v1/patients",
        headers=headers,
        json={
            "name": "Grandma Kamala",
            "relationship": "Grandmother",
            "language": "ta",
            "timezone": "Asia/Kolkata",
        },
    )
    assert pat_resp.status_code == 201
    grandma_id = pat_resp.json()["id"]

    # Add medicine scheduled shortly
    med_resp = client.post(
        "/api/v1/medicines",
        headers=headers,
        json={
            "patient_id": grandma_id,
            "name": "Amlodipine",
            "dosage": "1 tablet",
            "quantity_per_dose": 1,
            "frequency": "Once daily",
            "schedule": ["23:55"],
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=3)).isoformat(),
            "stock": 10,
            "low_stock_threshold": 3,
        },
    )
    assert med_resp.status_code == 201

    # Today's schedule returns the dose
    sched = client.get(f"/api/v1/schedule/today?patient_id={grandma_id}", headers=headers)
    assert sched.status_code == 200
    assert len(sched.json()) == 1
    log_id = sched.json()[0]["id"]

    # Mark taken & verify stock deducted from 10 to 9
    take = client.post(f"/api/v1/schedule/{log_id}/take", headers=headers, json={"notes": "Taken with water"})
    assert take.status_code == 200
    assert take.json()["stock_remaining"] == 9.0

    # History, Stock, Dashboard, Settings endpoints all succeed
    assert client.get(f"/api/v1/schedule/history?patient_id={grandma_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/stock?patient_id={grandma_id}", headers=headers).json()[0]["stock"] == 9.0
    assert client.get(f"/api/v1/dashboard?patient_id={grandma_id}", headers=headers).json()["medicines_taken_today"] == 1
    assert client.put("/api/v1/settings", headers=headers, json={"theme": "Dark", "language": "ta"}).json()["theme"] == "Dark"
    assert client.get("/api/v1/settings/export-personal-data", headers=headers).status_code == 200


def test_vercel_entrypoint_loads_and_serves_root(client: TestClient) -> None:
    import sys

    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    from api.index import app as vercel_app
    from database import get_db

    vercel_app.dependency_overrides[get_db] = client.app.dependency_overrides[get_db]
    try:
        with TestClient(vercel_app) as vtc:
            res = vtc.get("/")
            assert res.status_code == 200
            assert "MediCare" in res.text
            assert vtc.get("/src/app.js").status_code == 200
    finally:
        vercel_app.dependency_overrides.clear()


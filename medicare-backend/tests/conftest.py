"""Pytest fixtures using isolated mongomock database (never touches production DB)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterator

import mongomock
import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("JWT_SECRET_KEY", "test_only_medicare_secret_key_at_least_32_chars")
os.environ.setdefault("DATABASE_NAME", "medicare_test_db")
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")

from config import reset_settings_cache
from database import get_db, mongo_manager
from main import create_app


@pytest.fixture(autouse=True)
def reset_db_and_settings() -> Iterator[None]:
    reset_settings_cache()
    mongo_manager.close()
    client = mongomock.MongoClient(tz_aware=True)
    mongo_manager.connect(client_override=client)
    yield
    mongo_manager.close()
    reset_settings_cache()


@pytest.fixture()
def db():
    return mongo_manager.get_db()


@pytest.fixture()
def client(db) -> Iterator[TestClient]:
    app = create_app(use_lifespan=False)
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def register_and_get_headers(
    client: TestClient,
    *,
    full_name: str = "Test User",
    email: str = "test@medicare.local",
    phone: str = "+919876543210",
    password: str = "SecurePass1",
) -> tuple[dict[str, str], dict]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "password": password,
            "confirm_password": password,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data

"""Settings and personal data export endpoints."""

from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pymongo.database import Database

from database import get_db
from models.settings import SettingsResponse, SettingsUpdateRequest
from routers.deps import get_current_user_id
from services import settings_service

router = APIRouter(prefix="/api/v1/settings", tags=["Settings"])


@router.get("", response_model=SettingsResponse)
def get_settings_endpoint(
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> SettingsResponse:
    return settings_service.get_user_settings(db, user_id)


@router.put("", response_model=SettingsResponse)
def update_settings_endpoint(
    payload: SettingsUpdateRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> SettingsResponse:
    return settings_service.update_user_settings(db, user_id, payload)


@router.get("/export-personal-data")
def export_personal_data(
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> Response:
    payload = settings_service.export_personal_data_json(db, user_id)
    return Response(
        content=payload,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="medicare_personal_data.json"'},
    )

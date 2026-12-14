"""Real-time dashboard analytics endpoint."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from database import get_db
from routers.deps import get_current_user_id
from services import report_service

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


@router.get("")
def dashboard_summary(
    patient_id: str | None = Query(default=None),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return report_service.get_dashboard_summary(db, user_id, patient_id=patient_id)

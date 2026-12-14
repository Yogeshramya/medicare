"""Health records endpoints."""

from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from pymongo.database import Database

from database import get_db
from models.health_record import HealthRecordCreateRequest, HealthRecordResponse
from routers.deps import get_current_user_id
from services import health_service

router = APIRouter(prefix="/api/v1/health-records", tags=["Health Records"])


@router.get("", response_model=list[HealthRecordResponse])
def list_records(
    patient_id: str | None = Query(default=None),
    record_type: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> list[HealthRecordResponse]:
    return health_service.list_health_records(
        db,
        user_id,
        patient_id=patient_id,
        record_type=record_type,
        limit=limit,
    )


@router.post("", response_model=HealthRecordResponse, status_code=status.HTTP_201_CREATED)
def create_record(
    payload: HealthRecordCreateRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> HealthRecordResponse:
    return health_service.create_health_record(db, user_id, payload)


@router.delete("/{record_id}")
def delete_record(
    record_id: str,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> dict[str, str]:
    health_service.delete_health_record(db, user_id, record_id)
    return {"message": "Health record deleted."}


@router.get("/export/csv")
def export_records_csv(
    patient_id: str | None = Query(default=None),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> Response:
    content = health_service.export_health_records_csv(db, user_id, patient_id=patient_id)
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="medicare_health_records.csv"'},
    )

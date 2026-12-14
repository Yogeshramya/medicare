"""Medicine CRUD endpoints."""

from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from database import get_db
from models.medicine import MedicineCreateRequest, MedicineResponse, MedicineUpdateRequest
from routers.deps import get_current_user_id
from services import medicine_service

router = APIRouter(prefix="/api/v1/medicines", tags=["Medicines"])


@router.get("", response_model=list[MedicineResponse])
def list_medicines(
    patient_id: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    search: str | None = Query(default=None),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> list[MedicineResponse]:
    return medicine_service.list_medicines(
        db,
        user_id,
        patient_id=patient_id,
        include_archived=include_archived,
        search=search,
    )


@router.get("/{medicine_id}", response_model=MedicineResponse)
def get_medicine(
    medicine_id: str,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> MedicineResponse:
    return medicine_service.get_medicine(db, user_id, medicine_id)


@router.post("", response_model=MedicineResponse, status_code=status.HTTP_201_CREATED)
def create_medicine(
    payload: MedicineCreateRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> MedicineResponse:
    return medicine_service.create_medicine(db, user_id, payload)


@router.put("/{medicine_id}", response_model=MedicineResponse)
def update_medicine(
    medicine_id: str,
    payload: MedicineUpdateRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> MedicineResponse:
    return medicine_service.update_medicine(db, user_id, medicine_id, payload)


@router.post("/{medicine_id}/archive", response_model=MedicineResponse)
def archive_medicine(
    medicine_id: str,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> MedicineResponse:
    return medicine_service.archive_medicine(db, user_id, medicine_id)

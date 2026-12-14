"""Patient profile management endpoints."""

from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from database import get_db
from models.patient import PatientCreateRequest, PatientResponse, PatientUpdateRequest
from routers.deps import get_current_user_id
from services import patient_service

router = APIRouter(prefix="/api/v1/patients", tags=["Patients"])


@router.get("", response_model=list[PatientResponse])
def list_patients(
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> list[PatientResponse]:
    return patient_service.list_patients(db, user_id)


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient(
    payload: PatientCreateRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> PatientResponse:
    return patient_service.create_patient(db, user_id, payload)


@router.put("/{patient_id}", response_model=PatientResponse)
def update_patient(
    patient_id: str,
    payload: PatientUpdateRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> PatientResponse:
    return patient_service.update_patient(db, user_id, patient_id, payload)


@router.delete("/{patient_id}")
def delete_patient(
    patient_id: str,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> dict[str, str]:
    patient_service.delete_patient(db, user_id, patient_id)
    return {"message": "Patient profile deleted."}

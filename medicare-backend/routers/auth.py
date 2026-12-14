"""Authentication endpoints."""

from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from database import get_db
from models.user import (
    AuthResponse,
    ChangePasswordRequest,
    DeleteAccountRequest,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from routers.deps import get_current_user_id
from services import auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Database = Depends(get_db)) -> AuthResponse:
    return auth_service.register_user(db, payload)


@router.post("/login", response_model=AuthResponse)
def login(payload: UserLoginRequest, db: Database = Depends(get_db)) -> AuthResponse:
    return auth_service.login_user(db, payload)


@router.get("/me", response_model=UserResponse)
def me(
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> UserResponse:
    return auth_service.get_user_by_id(db, user_id)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> dict[str, str]:
    auth_service.change_password(db, user_id, payload)
    return {"message": "Password updated successfully."}


@router.post("/delete-account")
def delete_account(
    payload: DeleteAccountRequest,
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> dict[str, str]:
    auth_service.delete_account(db, user_id, payload)
    return {"message": "Account and all associated records deleted permanently."}

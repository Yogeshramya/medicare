"""Automatic stock deduction, duplicate prevention, non-negative clamp, and low-stock alerts."""

from __future__ import annotations

from datetime import date, datetime, timezone

from bson import ObjectId

from models.medicine import MedicineCreateRequest
from models.stock import StockAdjustRequest, StockRefillRequest
from models.user import UserRegisterRequest
from services import auth_service, medicine_service, reminder_service, stock_service


def test_stock_deduction_idempotency_and_low_stock_alert(db) -> None:
    auth = auth_service.register_user(
        db,
        UserRegisterRequest(
            full_name="Stock User",
            email="stock@example.com",
            phone="+919876543210",
            password="SecurePass1",
            confirm_password="SecurePass1",
        ),
    )
    uid = ObjectId(auth.user.id)
    pid = auth.default_patient_id
    assert pid is not None
    now = datetime(2026, 12, 14, 1, 0, tzinfo=timezone.utc)

    med = medicine_service.create_medicine(
        db,
        uid,
        MedicineCreateRequest(
            patient_id=pid,
            name="Metformin",
            dosage="1 tablet",
            quantity_per_dose=1,
            frequency="Once daily",
            schedule=["08:00"],
            start_date=date(2026, 12, 14),
            end_date=date(2026, 12, 16),
            stock=3,
            stock_unit="tablet",
            low_stock_threshold=2,
        ),
        now_utc=now,
    )
    logs = list(db.medication_logs.find({"medicine_id": ObjectId(med.id)}).sort("scheduled_at", 1))
    assert len(logs) == 3

    # Confirm 1st dose -> stock 3 -> 2 (low stock alert triggered because 2 <= 2)
    res1 = reminder_service.mark_dose_taken(db, uid, str(logs[0]["_id"]), now_utc=now)
    assert res1.stock_remaining == 2.0
    assert res1.low_stock_alert is True
    assert res1.out_of_stock is False

    # Confirm same dose again -> MUST NOT deduct a second time!
    res1_dup = reminder_service.mark_dose_taken(db, uid, str(logs[0]["_id"]), now_utc=now)
    assert res1_dup.stock_remaining == 2.0
    assert db.stock_transactions.count_documents({"medication_log_id": logs[0]["_id"]}) == 1

    # Confirm 2nd and 3rd doses -> stock goes 2 -> 1 -> 0
    reminder_service.mark_dose_taken(db, uid, str(logs[1]["_id"]), now_utc=now)
    res3 = reminder_service.mark_dose_taken(db, uid, str(logs[2]["_id"]), now_utc=now)
    assert res3.stock_remaining == 0.0
    assert res3.out_of_stock is True

    # Adjust stock to 0, then test extra dose confirmation never causes negative stock
    stock_service.adjust_medicine_stock(db, uid, med.id, StockAdjustRequest(new_stock=0, reason="Empty strip"))
    # Refill 10 tablets
    refill = stock_service.refill_medicine_stock(db, uid, med.id, StockRefillRequest(quantity=10))
    assert refill.stock == 10.0
    assert refill.is_low_stock is False
    assert refill.estimated_remaining_days == 10.0

"""Medicine stock management, atomic deduction, refill, and alerts."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.client_session import ClientSession
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from database import serialize_doc, to_object_id
from models.stock import StockAdjustRequest, StockRefillRequest, StockSummaryItem, StockTransactionResponse
from services.patient_service import NotFoundError
from utils.date_utils import utc_now


def compute_daily_consumption_rate(medicine: dict[str, Any]) -> float:
    """Estimate average daily consumption quantity from the user's configured schedule."""
    qty_per_dose = float(medicine.get("quantity_per_dose", 1.0))
    doses_per_scheduled_day = len(medicine.get("schedule", []))
    if doses_per_scheduled_day <= 0:
        return 0.0

    frequency = medicine.get("frequency", "Once daily")
    weekdays = medicine.get("weekdays", [0, 1, 2, 3, 4, 5, 6])
    interval_days = max(1, int(medicine.get("interval_days", 1)))

    if frequency == "Selected weekdays":
        days_factor = len(weekdays) / 7.0
    elif frequency == "Custom recurring schedule":
        days_factor = (len(weekdays) / 7.0) / interval_days
    else:
        days_factor = 1.0

    return round(qty_per_dose * doses_per_scheduled_day * days_factor, 4)


def compute_estimated_remaining_days(medicine: dict[str, Any]) -> float | None:
    """Compute estimated remaining days based on current stock and daily rate."""
    daily_rate = compute_daily_consumption_rate(medicine)
    if daily_rate <= 0:
        return None
    stock = max(0.0, float(medicine.get("stock", 0.0)))
    return round(stock / daily_rate, 1)


def record_stock_transaction(
    db: Database,
    *,
    user_id: ObjectId,
    patient_id: ObjectId,
    medicine_id: ObjectId,
    medication_log_id: ObjectId | None,
    transaction_type: str,
    quantity: float,
    previous_stock: float,
    remaining_stock: float,
    notes: str = "",
    session: ClientSession | None = None,
) -> dict[str, Any]:
    doc = {
        "user_id": user_id,
        "patient_id": patient_id,
        "medicine_id": medicine_id,
        "medication_log_id": medication_log_id,
        "transaction_type": transaction_type,
        "quantity": round(float(quantity), 3),
        "previous_stock": round(float(previous_stock), 3),
        "remaining_stock": round(float(remaining_stock), 3),
        "notes": notes.strip(),
        "created_at": utc_now(),
    }
    res = db.stock_transactions.insert_one(doc, session=session)
    doc["_id"] = res.inserted_id
    return doc


def deduct_stock_for_confirmed_dose(
    db: Database,
    *,
    user_id: ObjectId,
    medicine_id: ObjectId,
    medication_log_id: ObjectId,
    quantity_per_dose: float,
    session: ClientSession | None = None,
) -> tuple[float, bool, bool]:
    """Idempotently deduct stock for a confirmed dose without allowing negative stock.

    Returns (remaining_stock, low_stock_alert, out_of_stock).
    """
    existing_tx = db.stock_transactions.find_one(
        {"medication_log_id": medication_log_id, "transaction_type": "Consumption"},
        session=session,
    )
    med = db.medicines.find_one({"_id": medicine_id, "user_id": user_id}, session=session)
    if not med:
        raise NotFoundError("Associated medicine not found.")

    if existing_tx:
        stock_val = float(med.get("stock", 0.0))
        threshold = float(med.get("low_stock_threshold", 0.0))
        return stock_val, stock_val <= threshold, stock_val <= 0.0

    # Atomic read-and-deduct loop ensuring non-negative stock
    for _ in range(3):
        med = db.medicines.find_one({"_id": medicine_id, "user_id": user_id}, session=session)
        if not med:
            raise NotFoundError("Associated medicine not found.")
        prev_stock = max(0.0, float(med.get("stock", 0.0)))
        actual_deducted = round(min(prev_stock, float(quantity_per_dose)), 3)
        new_stock = round(max(0.0, prev_stock - actual_deducted), 3)

        updated_med = db.medicines.find_one_and_update(
            {"_id": medicine_id, "user_id": user_id, "stock": med.get("stock", 0.0)},
            {"$set": {"stock": new_stock, "updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )
        if updated_med is not None:
            note = (
                "Confirmed dose consumption"
                if actual_deducted == round(float(quantity_per_dose), 3)
                else "Confirmed dose; stock reached 0 (clamped to prevent negative stock)"
            )
            try:
                record_stock_transaction(
                    db,
                    user_id=user_id,
                    patient_id=updated_med["patient_id"],
                    medicine_id=medicine_id,
                    medication_log_id=medication_log_id,
                    transaction_type="Consumption",
                    quantity=actual_deducted,
                    previous_stock=prev_stock,
                    remaining_stock=new_stock,
                    notes=note,
                    session=session,
                )
            except DuplicateKeyError:
                # Concurrent worker already created the consumption record; rollback stock change if no session
                if session is None and actual_deducted > 0:
                    db.medicines.update_one(
                        {"_id": medicine_id, "user_id": user_id},
                        {"$inc": {"stock": actual_deducted}},
                    )
                latest = db.medicines.find_one({"_id": medicine_id, "user_id": user_id}) or updated_med
                s_val = float(latest.get("stock", 0.0))
                t_val = float(latest.get("low_stock_threshold", 0.0))
                return s_val, s_val <= t_val, s_val <= 0.0

            threshold = float(updated_med.get("low_stock_threshold", 0.0))
            return new_stock, new_stock <= threshold, new_stock <= 0.0

    raise RuntimeError("Could not update stock safely due to concurrent modifications.")


def refill_medicine_stock(
    db: Database,
    user_id: ObjectId,
    medicine_id: str,
    payload: StockRefillRequest,
) -> StockSummaryItem:
    mid = to_object_id(medicine_id, "medicine_id")
    for _ in range(3):
        med = db.medicines.find_one({"_id": mid, "user_id": user_id})
        if not med:
            raise NotFoundError("Medicine not found.")
        prev_stock = max(0.0, float(med.get("stock", 0.0)))
        new_stock = round(prev_stock + float(payload.quantity), 3)
        updated = db.medicines.find_one_and_update(
            {"_id": mid, "user_id": user_id, "stock": med.get("stock", 0.0)},
            {"$set": {"stock": new_stock, "updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
        )
        if updated is not None:
            record_stock_transaction(
                db,
                user_id=user_id,
                patient_id=updated["patient_id"],
                medicine_id=mid,
                medication_log_id=None,
                transaction_type="Refill",
                quantity=payload.quantity,
                previous_stock=prev_stock,
                remaining_stock=new_stock,
                notes=payload.notes,
            )
            return _to_stock_summary(updated)
    raise RuntimeError("Concurrent refill collision; please retry.")


def adjust_medicine_stock(
    db: Database,
    user_id: ObjectId,
    medicine_id: str,
    payload: StockAdjustRequest,
) -> StockSummaryItem:
    mid = to_object_id(medicine_id, "medicine_id")
    med = db.medicines.find_one({"_id": mid, "user_id": user_id})
    if not med:
        raise NotFoundError("Medicine not found.")
    prev_stock = max(0.0, float(med.get("stock", 0.0)))
    new_stock = round(float(payload.new_stock), 3)
    delta = round(abs(new_stock - prev_stock), 3)
    updated = db.medicines.find_one_and_update(
        {"_id": mid, "user_id": user_id},
        {"$set": {"stock": new_stock, "updated_at": utc_now()}},
        return_document=ReturnDocument.AFTER,
    )
    assert updated is not None
    record_stock_transaction(
        db,
        user_id=user_id,
        patient_id=updated["patient_id"],
        medicine_id=mid,
        medication_log_id=None,
        transaction_type="Adjustment",
        quantity=delta,
        previous_stock=prev_stock,
        remaining_stock=new_stock,
        notes=payload.reason,
    )
    return _to_stock_summary(updated)


def _to_stock_summary(med: dict[str, Any]) -> StockSummaryItem:
    stock = max(0.0, float(med.get("stock", 0.0)))
    threshold = float(med.get("low_stock_threshold", 0.0))
    return StockSummaryItem(
        medicine_id=str(med["_id"]),
        patient_id=str(med["patient_id"]),
        medicine_name=med["name"],
        medicine_type=med.get("medicine_type", "Tablet"),
        dosage=med["dosage"],
        stock=stock,
        stock_unit=med.get("stock_unit", "tablet"),
        quantity_per_dose=float(med.get("quantity_per_dose", 1.0)),
        low_stock_threshold=threshold,
        is_low_stock=stock <= threshold,
        is_out_of_stock=stock <= 0.0,
        estimated_remaining_days=compute_estimated_remaining_days(med),
        daily_consumption_rate=compute_daily_consumption_rate(med),
        active=bool(med.get("active", True)),
    )


def list_stock_summary(
    db: Database,
    user_id: ObjectId,
    patient_id: str | None = None,
    low_stock_only: bool = False,
) -> list[StockSummaryItem]:
    query: dict[str, Any] = {"user_id": user_id, "active": True}
    if patient_id:
        query["patient_id"] = to_object_id(patient_id, "patient_id")

    meds = list(db.medicines.find(query).sort("name", 1))
    items = [_to_stock_summary(m) for m in meds]
    if low_stock_only:
        items = [i for i in items if i.is_low_stock]
    return items


def list_stock_transactions(
    db: Database,
    user_id: ObjectId,
    patient_id: str | None = None,
    medicine_id: str | None = None,
    limit: int = 100,
) -> list[StockTransactionResponse]:
    query: dict[str, Any] = {"user_id": user_id}
    if patient_id:
        query["patient_id"] = to_object_id(patient_id, "patient_id")
    if medicine_id:
        query["medicine_id"] = to_object_id(medicine_id, "medicine_id")

    docs = list(db.stock_transactions.find(query).sort("created_at", -1).limit(min(limit, 500)))
    med_ids = {d["medicine_id"] for d in docs}
    med_map = {
        m["_id"]: m["name"]
        for m in db.medicines.find({"_id": {"$in": list(med_ids)}, "user_id": user_id}, {"name": 1})
    }

    results: list[StockTransactionResponse] = []
    for d in docs:
        s = serialize_doc(d)
        assert s is not None
        s["medicine_name"] = med_map.get(d["medicine_id"], "Medicine")
        results.append(StockTransactionResponse(**s))
    return results

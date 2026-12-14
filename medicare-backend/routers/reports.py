"""Medication adherence reports and PDF/Excel/CSV export endpoints."""

from __future__ import annotations

from datetime import date
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pymongo.database import Database

from database import get_db
from routers.deps import get_current_user_id
from services import report_service

router = APIRouter(prefix="/api/v1/reports", tags=["Reports & Analytics"])


@router.get("")
def get_report(
    start_date: date = Query(...),
    end_date: date = Query(...),
    patient_id: str | None = Query(default=None),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return report_service.generate_report(
        db,
        user_id,
        start_date=start_date,
        end_date=end_date,
        patient_id=patient_id,
    )


@router.get("/export/{fmt}")
def export_report(
    fmt: str,
    start_date: date = Query(...),
    end_date: date = Query(...),
    patient_id: str | None = Query(default=None),
    user_id: ObjectId = Depends(get_current_user_id),
    db: Database = Depends(get_db),
) -> Response:
    fmt_clean = fmt.lower().strip()
    report = report_service.generate_report(
        db,
        user_id,
        start_date=start_date,
        end_date=end_date,
        patient_id=patient_id,
    )
    filename_base = f"medicare_report_{start_date.isoformat()}_to_{end_date.isoformat()}"

    if fmt_clean == "pdf":
        data = report_service.export_report_pdf(report)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename_base}.pdf"'},
        )
    if fmt_clean in {"xlsx", "excel"}:
        data = report_service.export_report_excel(report)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename_base}.xlsx"'},
        )
    if fmt_clean == "csv":
        data = report_service.export_report_csv(report)
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename_base}.csv"'},
        )
    raise ValueError("Unsupported export format. Use 'pdf', 'xlsx', or 'csv'.")

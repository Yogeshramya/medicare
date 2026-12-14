"""Real-time dashboard analytics, adherence reports, and PDF/Excel/CSV exports."""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any

from bson import ObjectId
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pymongo.database import Database
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from database import serialize_doc, to_object_id
from services.patient_service import NotFoundError
from services.reminder_service import get_today_schedule
from services.scheduler_service import ensure_upcoming_logs_for_user, refresh_dose_statuses
from services.stock_service import list_stock_summary
from utils.date_utils import ensure_utc, patient_today, tracking_period_close_utc, utc_now


def _get_user_grace_minutes(db: Database, user_id: ObjectId) -> int:
    s = db.settings.find_one({"user_id": user_id})
    return int(s.get("notification_grace_minutes", 15)) if s else 15


def _is_completed_tracking_dose(log: dict[str, Any], now: datetime, grace_minutes: int) -> bool:
    """Return True if the dose counts in the adherence denominator.

    Excludes Cancelled doses and future/active-window unconfirmed doses.
    Includes Taken, Skipped, Missed, and any non-cancelled dose whose tracking period has closed.
    """
    status = log.get("status", "Upcoming")
    if status == "Cancelled":
        return False
    if status in {"Taken", "Skipped", "Missed"}:
        return True
    close_utc = tracking_period_close_utc(
        ensure_utc(log["scheduled_at"]),
        log.get("timezone", "Asia/Kolkata"),
        grace_minutes,
    )
    return now >= close_utc


def compute_adherence_metrics(
    logs: list[dict[str, Any]],
    *,
    now_utc: datetime | None = None,
    grace_minutes: int = 15,
) -> dict[str, Any]:
    """Compute exact medication adherence stats following the MediCare formula."""
    now = ensure_utc(now_utc) if now_utc else utc_now()

    non_cancelled = [d for d in logs if d.get("status") != "Cancelled"]
    taken = sum(1 for d in non_cancelled if d.get("status") == "Taken")
    missed = sum(1 for d in non_cancelled if d.get("status") == "Missed")
    skipped = sum(1 for d in non_cancelled if d.get("status") == "Skipped")
    overdue = sum(1 for d in non_cancelled if d.get("status") == "Overdue")
    pending = sum(1 for d in non_cancelled if d.get("status") in {"Upcoming", "Due", "Snoozed"})
    cancelled = sum(1 for d in logs if d.get("status") == "Cancelled")

    completed_doses = [d for d in non_cancelled if _is_completed_tracking_dose(d, now, grace_minutes)]
    denominator = len(completed_doses)
    adherence_pct = round((taken / denominator) * 100.0, 1) if denominator > 0 else None

    return {
        "total_scheduled": len(non_cancelled),
        "taken_count": taken,
        "missed_count": missed,
        "skipped_count": skipped,
        "overdue_count": overdue,
        "pending_count": pending,
        "cancelled_count": cancelled,
        "completed_tracking_count": denominator,
        "adherence_percentage": adherence_pct,
        "denominator_label": (
            f"{taken} taken out of {denominator} completed scheduled doses (cancelled & future doses excluded)"
            if denominator > 0
            else "No completed scheduled doses in this period (cancelled & future doses excluded)"
        ),
    }


def get_dashboard_summary(
    db: Database,
    user_id: ObjectId,
    patient_id: str | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Build real-time dashboard metrics, charts, next dose countdown, and today's timeline."""
    now = ensure_utc(now_utc) if now_utc else utc_now()
    pid = to_object_id(patient_id, "patient_id") if patient_id else None

    if pid is not None:
        patient = db.patients.find_one({"_id": pid, "user_id": user_id})
        if not patient:
            raise NotFoundError("Patient profile not found.")
        tz_name = patient.get("timezone", "Asia/Kolkata")
    else:
        first_p = db.patients.find_one({"user_id": user_id})
        tz_name = first_p.get("timezone", "Asia/Kolkata") if first_p else "Asia/Kolkata"

    ensure_upcoming_logs_for_user(db, user_id, pid, horizon_days=2, now_utc=now)
    refresh_dose_statuses(db, user_id, pid, now_utc=now)
    grace = _get_user_grace_minutes(db, user_id)

    med_query: dict[str, Any] = {"user_id": user_id, "active": True}
    if pid is not None:
        med_query["patient_id"] = pid
    total_active_medicines = db.medicines.count_documents(med_query)

    low_stock_items = list_stock_summary(db, user_id, patient_id=patient_id, low_stock_only=True)
    today_timeline = get_today_schedule(db, user_id, patient_id=patient_id, now_utc=now)

    today_scheduled = len(today_timeline)
    today_taken = sum(1 for item in today_timeline if item.status == "Taken")
    today_pending = sum(1 for item in today_timeline if item.status in {"Upcoming", "Due", "Snoozed"})
    today_overdue = sum(1 for item in today_timeline if item.status == "Overdue")

    today_local = patient_today(tz_name, now)
    start_30 = (today_local - timedelta(days=29)).isoformat()
    end_today = today_local.isoformat()

    log_query: dict[str, Any] = {
        "user_id": user_id,
        "local_date": {"$gte": start_30, "$lte": end_today},
    }
    if pid is not None:
        log_query["patient_id"] = pid
    recent_logs = list(db.medication_logs.find(log_query).sort("scheduled_at", 1))

    # Weekly (last 7 days) adherence bar chart
    logs_by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in recent_logs:
        logs_by_date[d["local_date"]].append(d)

    weekly_chart: list[dict[str, Any]] = []
    for offset in range(6, -1, -1):
        day_d = today_local - timedelta(days=offset)
        day_iso = day_d.isoformat()
        stats = compute_adherence_metrics(logs_by_date.get(day_iso, []), now_utc=now, grace_minutes=grace)
        weekly_chart.append(
            {
                "date": day_iso,
                "label": day_d.strftime("%a"),
                "adherence_percentage": stats["adherence_percentage"],
                "taken": stats["taken_count"],
                "completed": stats["completed_tracking_count"],
            }
        )

    # Monthly (last 30 days) adherence line chart
    monthly_chart: list[dict[str, Any]] = []
    for offset in range(29, -1, -1):
        day_d = today_local - timedelta(days=offset)
        day_iso = day_d.isoformat()
        stats = compute_adherence_metrics(logs_by_date.get(day_iso, []), now_utc=now, grace_minutes=grace)
        monthly_chart.append(
            {
                "date": day_iso,
                "label": day_d.strftime("%d %b"),
                "adherence_percentage": stats["adherence_percentage"],
                "taken": stats["taken_count"],
                "completed": stats["completed_tracking_count"],
            }
        )

    overall_7d_logs = [d for d in recent_logs if d["local_date"] >= (today_local - timedelta(days=6)).isoformat()]
    overall_stats = compute_adherence_metrics(overall_7d_logs, now_utc=now, grace_minutes=grace)

    # Next upcoming or snoozed/due medicine
    next_query: dict[str, Any] = {
        "user_id": user_id,
        "status": {"$in": ["Due", "Overdue", "Snoozed", "Upcoming"]},
    }
    if pid is not None:
        next_query["patient_id"] = pid
    candidate_logs = list(db.medication_logs.find(next_query).sort("scheduled_at", 1).limit(20))

    next_dose_doc = None
    next_target_utc = None
    for cand in candidate_logs:
        target = (
            ensure_utc(cand["snoozed_until"])
            if cand["status"] == "Snoozed" and cand.get("snoozed_until")
            else ensure_utc(cand["scheduled_at"])
        )
        if next_target_utc is None or target < next_target_utc:
            next_target_utc = target
            next_dose_doc = cand

    next_medicine = None
    countdown_seconds = None
    if next_dose_doc is not None and next_target_utc is not None:
        countdown_seconds = max(0, int((next_target_utc - now).total_seconds()))
        s = serialize_doc(next_dose_doc)
        assert s is not None
        p_doc = db.patients.find_one({"_id": next_dose_doc["patient_id"], "user_id": user_id}, {"name": 1})
        s["patient_name"] = p_doc.get("name", "Patient") if p_doc else "Patient"
        next_medicine = s

    return {
        "server_time_utc": now,
        "timezone": tz_name,
        "total_active_medicines": total_active_medicines,
        "today_scheduled_doses": today_scheduled,
        "medicines_taken_today": today_taken,
        "pending_doses": today_pending,
        "overdue_doses": today_overdue,
        "low_stock_medicines": len(low_stock_items),
        "low_stock_items": [item.model_dump() for item in low_stock_items],
        "adherence_percentage": overall_stats["adherence_percentage"],
        "adherence_denominator_label": overall_stats["denominator_label"],
        "next_medicine": next_medicine,
        "countdown_seconds": countdown_seconds,
        "weekly_adherence_chart": weekly_chart,
        "monthly_adherence_chart": monthly_chart,
        "doughnut_chart": {
            "taken": overall_stats["taken_count"],
            "missed": overall_stats["missed_count"],
            "skipped": overall_stats["skipped_count"],
            "pending": overall_stats["pending_count"] + overall_stats["overdue_count"],
        },
        "today_timeline": [item.model_dump() for item in today_timeline],
    }


def generate_report(
    db: Database,
    user_id: ObjectId,
    *,
    start_date: date,
    end_date: date,
    patient_id: str | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Generate structured daily, weekly, monthly, or custom date-range adherence report."""
    if end_date < start_date:
        raise ValueError("end_date cannot be earlier than start_date.")

    now = ensure_utc(now_utc) if now_utc else utc_now()
    pid = to_object_id(patient_id, "patient_id") if patient_id else None
    if pid is not None:
        get_patient_doc = db.patients.find_one({"_id": pid, "user_id": user_id})
        if not get_patient_doc:
            raise NotFoundError("Patient profile not found.")

    ensure_upcoming_logs_for_user(db, user_id, pid, horizon_days=1, now_utc=now)
    refresh_dose_statuses(db, user_id, pid, now_utc=now)
    grace = _get_user_grace_minutes(db, user_id)

    query: dict[str, Any] = {
        "user_id": user_id,
        "local_date": {"$gte": start_date.isoformat(), "$lte": end_date.isoformat()},
    }
    if pid is not None:
        query["patient_id"] = pid

    logs = list(db.medication_logs.find(query).sort("scheduled_at", 1))
    patients = {
        p["_id"]: p
        for p in db.patients.find({"user_id": user_id})
    }

    overall = compute_adherence_metrics(logs, now_utc=now, grace_minutes=grace)

    # Medication-wise breakdown
    by_med: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in logs:
        by_med[str(d["medicine_id"])].append(d)

    med_breakdown: list[dict[str, Any]] = []
    for med_id_str, med_logs in by_med.items():
        m_stats = compute_adherence_metrics(med_logs, now_utc=now, grace_minutes=grace)
        sample = med_logs[0]
        med_breakdown.append(
            {
                "medicine_id": med_id_str,
                "medicine_name": sample.get("medicine_name", "Medicine"),
                "dosage": sample.get("dosage", ""),
                **m_stats,
            }
        )
    med_breakdown.sort(key=lambda x: x["medicine_name"].lower())

    # Patient-wise breakdown
    by_patient: dict[ObjectId, list[dict[str, Any]]] = defaultdict(list)
    for d in logs:
        by_patient[d["patient_id"]].append(d)

    patient_breakdown: list[dict[str, Any]] = []
    for pat_oid, pat_logs in by_patient.items():
        p_stats = compute_adherence_metrics(pat_logs, now_utc=now, grace_minutes=grace)
        p_info = patients.get(pat_oid, {})
        patient_breakdown.append(
            {
                "patient_id": str(pat_oid),
                "patient_name": p_info.get("name", "Patient"),
                "relationship": p_info.get("relationship", ""),
                **p_stats,
            }
        )

    # Stock usage during date range
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=now.tzinfo)
    end_dt = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=now.tzinfo)
    tx_query: dict[str, Any] = {
        "user_id": user_id,
        "created_at": {"$gte": start_dt, "$lt": end_dt},
    }
    if pid is not None:
        tx_query["patient_id"] = pid
    tx_docs = list(db.stock_transactions.find(tx_query))
    med_names = {m["_id"]: m["name"] for m in db.medicines.find({"user_id": user_id}, {"name": 1})}

    usage_map: dict[ObjectId, dict[str, float]] = defaultdict(lambda: {"consumed": 0.0, "refilled": 0.0})
    for tx in tx_docs:
        mid = tx["medicine_id"]
        if tx["transaction_type"] == "Consumption":
            usage_map[mid]["consumed"] += float(tx.get("quantity", 0.0))
        elif tx["transaction_type"] == "Refill":
            usage_map[mid]["refilled"] += float(tx.get("quantity", 0.0))

    stock_usage = [
        {
            "medicine_id": str(mid),
            "medicine_name": med_names.get(mid, "Medicine"),
            "consumed": round(vals["consumed"], 3),
            "refilled": round(vals["refilled"], 3),
        }
        for mid, vals in usage_map.items()
    ]

    selected_patient_name = (
        patients[pid]["name"] if pid is not None and pid in patients else "All Family Profiles"
    )

    serialized_logs = []
    for d in logs:
        s = serialize_doc(d)
        assert s is not None
        s["patient_name"] = patients.get(d["patient_id"], {}).get("name", "Patient")
        serialized_logs.append(s)

    return {
        "app_name": "MediCare – Smart Medicine Reminder",
        "generated_at_utc": now.isoformat(),
        "patient_name": selected_patient_name,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "summary": overall,
        "medication_wise": med_breakdown,
        "patient_wise": patient_breakdown,
        "stock_usage": stock_usage,
        "logs": serialized_logs,
    }


def export_report_csv(report: dict[str, Any]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([report["app_name"]])
    writer.writerow(["Patient", report["patient_name"], "Date Range", f"{report['start_date']} to {report['end_date']}"])
    writer.writerow(["Generated At (UTC)", report["generated_at_utc"]])
    writer.writerow([])

    s = report["summary"]
    writer.writerow(["Adherence %", s["adherence_percentage"] if s["adherence_percentage"] is not None else "N/A"])
    writer.writerow(["Denominator", s["denominator_label"]])
    writer.writerow(["Total Scheduled", s["total_scheduled"], "Taken", s["taken_count"], "Missed", s["missed_count"], "Skipped", s["skipped_count"], "Overdue", s["overdue_count"], "Pending", s["pending_count"]])
    writer.writerow([])

    writer.writerow(["Patient", "Medicine", "Dosage", "Scheduled Date", "Scheduled Time", "Status", "Taken At (UTC)", "Snooze Count", "Notes"])
    for log in report["logs"]:
        writer.writerow(
            [
                log.get("patient_name", ""),
                log.get("medicine_name", ""),
                log.get("dosage", ""),
                log.get("local_date", ""),
                log.get("local_time", ""),
                log.get("status", ""),
                log.get("taken_at") or "",
                log.get("snooze_count", 0),
                log.get("notes", ""),
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


def export_report_excel(report: dict[str, Any]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"

    header_fill = PatternFill(start_color="0D9488", end_color="0D9488", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=12)
    title_font = Font(color="0D9488", bold=True, size=15)

    ws["A1"] = report["app_name"]
    ws["A1"].font = title_font
    ws["A2"] = f"Patient: {report['patient_name']}"
    ws["A3"] = f"Date Range: {report['start_date']} to {report['end_date']}"
    ws["A4"] = f"Generated At (UTC): {report['generated_at_utc']}"

    s = report["summary"]
    rows = [
        ("Adherence Percentage", f"{s['adherence_percentage']}%" if s["adherence_percentage"] is not None else "N/A"),
        ("Formula Basis", s["denominator_label"]),
        ("Total Scheduled Doses", s["total_scheduled"]),
        ("Confirmed Taken", s["taken_count"]),
        ("Missed", s["missed_count"]),
        ("Skipped", s["skipped_count"]),
        ("Overdue", s["overdue_count"]),
        ("Pending", s["pending_count"]),
    ]
    ws["A6"] = "Metric"
    ws["B6"] = "Value"
    for cell in (ws["A6"], ws["B6"]):
        cell.fill = header_fill
        cell.font = header_font

    for idx, (label, val) in enumerate(rows, start=7):
        ws[f"A{idx}"] = label
        ws[f"B{idx}"] = val

    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 62

    ws_med = wb.create_sheet("Medication Adherence")
    med_headers = ["Medicine", "Dosage", "Total", "Taken", "Missed", "Skipped", "Completed", "Adherence %"]
    ws_med.append(med_headers)
    for col in range(1, len(med_headers) + 1):
        c = ws_med.cell(row=1, column=col)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center")

    for item in report["medication_wise"]:
        ws_med.append(
            [
                item["medicine_name"],
                item["dosage"],
                item["total_scheduled"],
                item["taken_count"],
                item["missed_count"],
                item["skipped_count"],
                item["completed_tracking_count"],
                f"{item['adherence_percentage']}%" if item["adherence_percentage"] is not None else "N/A",
            ]
        )

    ws_logs = wb.create_sheet("Dose Logs")
    log_headers = ["Patient", "Medicine", "Dosage", "Date", "Time", "Status", "Snoozes", "Notes"]
    ws_logs.append(log_headers)
    for col in range(1, len(log_headers) + 1):
        c = ws_logs.cell(row=1, column=col)
        c.fill = header_fill
        c.font = header_font

    for log in report["logs"]:
        ws_logs.append(
            [
                log.get("patient_name", ""),
                log.get("medicine_name", ""),
                log.get("dosage", ""),
                log.get("local_date", ""),
                log.get("local_time", ""),
                log.get("status", ""),
                log.get("snooze_count", 0),
                log.get("notes", ""),
            ]
        )

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_report_pdf(report: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="MediCare Adherence Report")
    styles = getSampleStyleSheet()
    elements: list[Any] = []

    teal = colors.HexColor("#0D9488")
    light_bg = colors.HexColor("#F0FDFA")

    elements.append(Paragraph("<b>MediCare – Smart Medicine Reminder Report</b>", styles["Title"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(f"<b>Patient:</b> {report['patient_name']}", styles["Normal"]))
    elements.append(Paragraph(f"<b>Date Range:</b> {report['start_date']} to {report['end_date']}", styles["Normal"]))
    elements.append(Paragraph(f"<b>Generated At (UTC):</b> {report['generated_at_utc']}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    s = report["summary"]
    adh_text = f"{s['adherence_percentage']}%" if s["adherence_percentage"] is not None else "N/A"
    elements.append(Paragraph(f"<b>Adherence:</b> {adh_text}", styles["Heading2"]))
    elements.append(Paragraph(f"<i>{s['denominator_label']}</i>", styles["Normal"]))
    elements.append(Spacer(1, 8))

    kpi_data = [
        ["Scheduled", "Taken", "Missed", "Skipped", "Overdue", "Pending"],
        [
            str(s["total_scheduled"]),
            str(s["taken_count"]),
            str(s["missed_count"]),
            str(s["skipped_count"]),
            str(s["overdue_count"]),
            str(s["pending_count"]),
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[80, 80, 80, 80, 80, 80])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), teal),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (-1, -1), light_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]
        )
    )
    elements.append(kpi_table)
    elements.append(Spacer(1, 14))

    if report["medication_wise"]:
        elements.append(Paragraph("<b>Medication-wise Adherence</b>", styles["Heading3"]))
        med_rows = [["Medicine", "Dosage", "Taken", "Missed", "Skipped", "Adherence"]]
        for m in report["medication_wise"]:
            med_rows.append(
                [
                    m["medicine_name"],
                    m["dosage"],
                    str(m["taken_count"]),
                    str(m["missed_count"]),
                    str(m["skipped_count"]),
                    f"{m['adherence_percentage']}%" if m["adherence_percentage"] is not None else "N/A",
                ]
            )
        med_table = Table(med_rows, colWidths=[140, 100, 55, 55, 55, 75])
        med_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), teal),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ALIGN", (2, 1), (-1, -1), "CENTER"),
                ]
            )
        )
        elements.append(med_table)
        elements.append(Spacer(1, 14))

    if report["logs"]:
        elements.append(Paragraph("<b>Dose Log Details (up to 100 entries)</b>", styles["Heading3"]))
        log_rows = [["Date", "Time", "Patient", "Medicine", "Status"]]
        for log in report["logs"][:100]:
            log_rows.append(
                [
                    log.get("local_date", ""),
                    log.get("local_time", ""),
                    log.get("patient_name", "")[:18],
                    log.get("medicine_name", "")[:24],
                    log.get("status", ""),
                ]
            )
        log_table = Table(log_rows, colWidths=[80, 55, 110, 155, 80])
        log_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), teal),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ]
            )
        )
        elements.append(log_table)

    doc.build(elements)
    return buf.getvalue()

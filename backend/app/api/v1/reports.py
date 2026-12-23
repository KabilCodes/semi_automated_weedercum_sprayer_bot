from __future__ import annotations

import csv
import io
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, StreamingResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import DailySummary, User
from app.db.session import get_db
from app.services.robot_runtime import runtime

router = APIRouter(prefix="/robots", tags=["reports"])


def _fetch_daily(db: Session, robot_id: str, days: int) -> tuple[str, list[DailySummary]]:
    source = runtime.source
    start = date.today() - timedelta(days=days - 1)
    rows = db.scalars(
        select(DailySummary)
        .where(
            DailySummary.robot_id == robot_id,
            DailySummary.source == source,
            DailySummary.summary_date >= start,
        )
        .order_by(asc(DailySummary.summary_date))
    ).all()
    return source, list(rows)


@router.get("/{robot_id}/reports/summary")
def get_report_summary(
    robot_id: str,
    days: int = Query(default=30, ge=1, le=90),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    source, rows = _fetch_daily(db, robot_id, days)
    totals = {
        "working_hours": round(sum(r.working_hours for r in rows), 2),
        "weeds_detected": sum(r.weeds_detected for r in rows),
        "weeding_actions": sum(r.weeding_actions for r in rows),
        "weeds_verified_removed": sum(r.weeds_verified_removed for r in rows),
        "spray_duration_s": round(sum(r.spray_duration_s for r in rows), 1),
        "estimated_spray_volume_ml": round(sum(r.estimated_spray_volume_ml for r in rows), 1),
        "battery_energy_wh_est": round(sum(r.battery_energy_wh_est for r in rows), 1),
        "fault_count": sum(r.fault_count for r in rows),
    }
    return {
        "robot_id": robot_id,
        "source": source,
        "days": days,
        "totals": totals,
        "daily": [
            {
                "date": r.summary_date.isoformat(),
                "source": r.source,
                "working_hours": r.working_hours,
                "weeds_detected": r.weeds_detected,
                "weeding_actions": r.weeding_actions,
                "weeds_verified_removed": r.weeds_verified_removed,
                "spray_duration_s": r.spray_duration_s,
                "estimated_spray_volume_ml": r.estimated_spray_volume_ml,
                "battery_energy_wh_est": r.battery_energy_wh_est,
                "fault_count": r.fault_count,
            }
            for r in rows
        ],
    }


@router.get("/{robot_id}/reports/export.csv")
def export_csv(
    robot_id: str,
    days: int = Query(default=30, ge=1, le=90),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    source, rows = _fetch_daily(db, robot_id, days)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([f"# AgriGuardian Report | robot_id={robot_id} | source={source} | days={days}"])
    writer.writerow(
        [
            "date",
            "source",
            "working_hours",
            "weeds_detected",
            "weeding_actions",
            "weeds_verified_removed",
            "spray_duration_s",
            "estimated_spray_volume_ml",
            "battery_energy_wh_est",
            "fault_count",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.summary_date.isoformat(),
                r.source,
                r.working_hours,
                r.weeds_detected,
                r.weeding_actions,
                r.weeds_verified_removed,
                r.spray_duration_s,
                r.estimated_spray_volume_ml,
                r.battery_energy_wh_est,
                r.fault_count,
            ]
        )
    buf.seek(0)
    filename = f"agriguardian-{robot_id}-{source}-{days}d.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{robot_id}/reports/export.pdf")
def export_pdf(
    robot_id: str,
    days: int = Query(default=30, ge=1, le=90),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    source, rows = _fetch_daily(db, robot_id, days)
    pdf_buf = io.BytesIO()
    doc = SimpleDocTemplate(pdf_buf, pagesize=letter, title=f"AgriGuardian Report ({source})")
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"AgriGuardian Operational Report — {robot_id}", styles["Title"]),
        Paragraph(
            f"DATA SOURCE: <b>{source.upper()}</b> (single source only; simulated and hardware data are never mixed) | Period: last {days} days",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]
    data = [["Date", "Hours", "Detected", "Actions", "Verified", "Spray (mL est)", "Faults"]]
    for r in rows:
        data.append(
            [
                r.summary_date.isoformat(),
                f"{r.working_hours:.1f}",
                str(r.weeds_detected),
                str(r.weeding_actions),
                str(r.weeds_verified_removed),
                f"{r.estimated_spray_volume_ml:.0f}",
                str(r.fault_count),
            ]
        )
    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F3D2E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CDD8D2")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F6F5")]),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    filename = f"agriguardian-{robot_id}-{source}-{days}d.pdf"
    return Response(
        content=pdf_buf.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

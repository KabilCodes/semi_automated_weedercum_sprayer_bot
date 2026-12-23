from __future__ import annotations

from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_operator_or_admin
from app.db.models import User
from app.db.session import get_db
from app.services.audit_service import record_audit_log
from app.services.robot_runtime import runtime

router = APIRouter(prefix="/demo", tags=["demo"])


class FaultToggleRequest(BaseModel):
    active: bool


@router.get("/faults")
def get_demo_faults(_user: User = Depends(require_operator_or_admin)) -> dict[str, bool]:
    if not runtime.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo fault injection is disabled in REAL HARDWARE mode.",
        )
    return runtime.get_faults()


@router.post("/faults/{fault_name}")
def toggle_demo_fault(
    fault_name: str,
    payload: FaultToggleRequest,
    request: Request,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if not runtime.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo fault injection is disabled in REAL HARDWARE mode.",
        )
    try:
        faults = runtime.set_fault(fault_name, payload.active)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    record_audit_log(
        db,
        user_id=current_user.id,
        robot_id=runtime.robot_id,
        source="simulated",
        action=f"demo.fault.{fault_name}",
        result="INJECTED" if payload.active else "CLEARED",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"faults": faults, "telemetry": runtime.get_snapshot()["telemetry"]}

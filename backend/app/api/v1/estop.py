from __future__ import annotations

from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_operator_or_admin
from app.db.models import User
from app.db.session import get_db
from app.services.audit_service import record_audit_log
from app.services.robot_runtime import runtime

router = APIRouter(prefix="/robots", tags=["estop"])


class EstopResetRequest(BaseModel):
    confirmed: bool = False


@router.post("/{robot_id}/estop")
def trigger_estop(
    robot_id: str,
    request: Request,
    response: Response,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """One-tap E-Stop: CONFIRMED only after robot/simulator reports latched state."""
    res = runtime.trigger_estop()
    record_audit_log(
        db,
        user_id=current_user.id,
        robot_id=robot_id,
        source=runtime.source,
        action="estop.request",
        result=str(res["state"]),
        reason=str(res["message"]),
        ip_address=get_client_ip(request),
    )
    db.commit()
    if res["state"] == "NOT_SENT_OFFLINE":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif res["state"] == "NOT_CONFIRMED":
        response.status_code = status.HTTP_202_ACCEPTED
    return res


@router.post("/{robot_id}/estop/reset")
def reset_estop(
    robot_id: str,
    payload: EstopResetRequest,
    request: Request,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Separate confirmed reset after E-Stop."""
    if not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Emergency stop reset requires explicit confirmation.",
        )
    env, ack = runtime.send_command("ESTOP_RESET", {"confirmed": True}, ttl_ms=3000)
    record_audit_log(
        db,
        user_id=current_user.id,
        robot_id=robot_id,
        source=runtime.source,
        action="estop.reset",
        result=ack["lifecycle"],
        reason=ack.get("reason"),
        ip_address=get_client_ip(request),
    )
    db.commit()
    if ack["lifecycle"] != "COMPLETED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=ack.get("reason") or "Emergency stop reset rejected.",
        )
    return {"command": env, "ack": ack}

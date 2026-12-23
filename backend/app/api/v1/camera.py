from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.api.deps import get_current_user
from app.db.models import User
from app.services.camera_ticket import camera_ticket_store
from app.services.robot_runtime import runtime

router = APIRouter(prefix="/robots", tags=["camera"])


@router.post("/{robot_id}/camera/ticket")
def issue_camera_ticket(
    robot_id: str,
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    ticket = camera_ticket_store.issue(robot_id, current_user.id)
    return {"ticket": ticket, "source": runtime.source}


async def _mjpeg_generator():
    while True:
        frame = runtime.render_camera_jpeg()
        if frame is None:
            break
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n"
            + f"Content-Length: {len(frame)}\r\n\r\n".encode("ascii")
            + frame
            + b"\r\n"
        )
        await asyncio.sleep(0.18)


@router.get("/{robot_id}/camera/stream")
async def camera_stream(
    robot_id: str,
    ticket: str | None = Query(default=None),
) -> StreamingResponse:
    if not camera_ticket_store.verify(ticket, robot_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired camera stream ticket.",
        )
    if not runtime.is_demo:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Real hardware camera stream is not configured or Pi is offline.",
        )
    return StreamingResponse(
        _mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store"},
    )

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.security import decode_access_token
from app.services.control_lock import control_lock_manager
from app.services.robot_runtime import runtime

router = APIRouter()


@router.websocket("/ws/robots/{robot_id}")
async def robot_ws(
    websocket: WebSocket,
    robot_id: str,
    token: str | None = Query(default=None),
) -> None:
    if not token:
        await websocket.close(code=4401)
        return
    try:
        payload = decode_access_token(token)
    except jwt.InvalidTokenError:
        await websocket.close(code=4401)
        return

    user_id = str(payload.get("sub", ""))
    role = str(payload.get("role", "viewer"))
    await websocket.accept()

    queue = runtime.subscribe()
    # Immediately send initial snapshot so UI populates instantaneously
    snap = runtime.get_snapshot()
    await websocket.send_json(
        {
            "type": "state_tick",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "connections": snap["connections"],
            "telemetry": snap["telemetry"],
            "ai_status": snap["ai_status"],
            "estop_state": snap["estop_state"],
            "control_lock": snap["control_lock"],
            "events": [],
            "estop_unconfirmed_retrying": snap["estop_unconfirmed_retrying"],
        }
    )

    async def sender() -> None:
        while True:
            msg = await queue.get()
            await websocket.send_json(msg)

    async def receiver() -> None:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            if msg_type == "heartbeat" and role in ("admin", "operator"):
                control_lock_manager.ping(robot_id, user_id)
                runtime.send_command("HEARTBEAT", {}, ttl_ms=1500)

    send_task = asyncio.create_task(sender())
    recv_task = asyncio.create_task(receiver())
    try:
        done, pending = await asyncio.wait({send_task, recv_task}, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        for task in done:
            exc = task.exception()
            if exc and not isinstance(exc, WebSocketDisconnect):
                pass
    except WebSocketDisconnect:
        pass
    finally:
        runtime.unsubscribe(queue)
        send_task.cancel()
        recv_task.cancel()

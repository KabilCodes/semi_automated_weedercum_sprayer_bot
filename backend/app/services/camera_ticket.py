from __future__ import annotations

import secrets
import threading
import time


class CameraTicketStore:
    """Short-lived opaque tickets for MJPEG <img> tags so JWTs never sit in URLs."""

    def __init__(self, ttl_seconds: float = 120.0) -> None:
        self._ttl_seconds = ttl_seconds
        self._tickets: dict[str, tuple[str, str, float]] = {}
        self._lock = threading.Lock()

    def issue(self, robot_id: str, user_id: str) -> str:
        ticket = secrets.token_urlsafe(24)
        with self._lock:
            self._prune()
            self._tickets[ticket] = (robot_id, user_id, time.monotonic() + self._ttl_seconds)
        return ticket

    def verify(self, ticket: str | None, robot_id: str) -> bool:
        if not ticket:
            return False
        with self._lock:
            self._prune()
            entry = self._tickets.get(ticket)
            return entry is not None and entry[0] == robot_id

    def _prune(self) -> None:
        now = time.monotonic()
        expired = [k for k, v in self._tickets.items() if v[2] <= now]
        for k in expired:
            self._tickets.pop(k, None)


camera_ticket_store = CameraTicketStore()

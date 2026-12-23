from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass
class LockHolder:
    user_id: str
    full_name: str
    email: str
    acquired_at_mono: float
    last_ping_mono: float
    ttl_seconds: float = 60.0

    def as_dict(self) -> dict[str, object]:
        return {
            "user_id": self.user_id,
            "full_name": self.full_name,
            "email": self.email,
            "expires_in_s": max(0, int(self.ttl_seconds - (time.monotonic() - self.last_ping_mono))),
        }


class ControlLockManager:
    """Enforces single Operator/Admin control lock while allowing global E-Stop."""

    def __init__(self, ttl_seconds: float = 60.0) -> None:
        self._ttl_seconds = ttl_seconds
        self._holders: dict[str, LockHolder] = {}
        self._lock = threading.Lock()

    def _prune(self, robot_id: str) -> LockHolder | None:
        holder = self._holders.get(robot_id)
        if holder and (time.monotonic() - holder.last_ping_mono) > self._ttl_seconds:
            self._holders.pop(robot_id, None)
            return None
        return holder

    def get(self, robot_id: str) -> dict[str, object] | None:
        with self._lock:
            holder = self._prune(robot_id)
            return holder.as_dict() if holder else None

    def acquire(self, robot_id: str, user_id: str, full_name: str, email: str) -> tuple[bool, dict[str, object] | None, str]:
        with self._lock:
            holder = self._prune(robot_id)
            now = time.monotonic()
            if holder is not None and holder.user_id != user_id:
                return False, holder.as_dict(), f"Control lock is held by {holder.full_name}."
            new_holder = LockHolder(
                user_id=user_id,
                full_name=full_name,
                email=email,
                acquired_at_mono=holder.acquired_at_mono if holder else now,
                last_ping_mono=now,
                ttl_seconds=self._ttl_seconds,
            )
            self._holders[robot_id] = new_holder
            return True, new_holder.as_dict(), "Control lock acquired."

    def ping(self, robot_id: str, user_id: str) -> bool:
        with self._lock:
            holder = self._prune(robot_id)
            if holder and holder.user_id == user_id:
                holder.last_ping_mono = time.monotonic()
                return True
            return False

    def release(self, robot_id: str, user_id: str, force: bool = False) -> bool:
        with self._lock:
            holder = self._prune(robot_id)
            if holder is None:
                return False
            if force or holder.user_id == user_id:
                self._holders.pop(robot_id, None)
                return True
            return False

    def clear_robot(self, robot_id: str) -> None:
        with self._lock:
            self._holders.pop(robot_id, None)


control_lock_manager = ControlLockManager()

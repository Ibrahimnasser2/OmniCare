"""In-memory per-user session memory for multi-turn claim submission."""

from __future__ import annotations

import threading
from typing import Any


class ConversationMemory:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: dict[str, dict[str, Any]] = {}

    def get(self, user_id: str) -> dict[str, Any]:
        with self._lock:
            return dict(self._store.get(user_id, {}))

    def update(self, user_id: str, **fields: Any) -> dict[str, Any]:
        with self._lock:
            current = dict(self._store.get(user_id, {}))
            current.update(fields)
            self._store[user_id] = current
            return dict(current)

    def set_pending_claim(self, user_id: str, payload: dict[str, Any]) -> None:
        self.update(user_id, pending_claim=payload)

    def get_pending_claim(self, user_id: str) -> dict[str, Any]:
        pending = self.get(user_id).get("pending_claim") or {}
        return dict(pending)

    def clear_pending_claim(self, user_id: str) -> None:
        with self._lock:
            current = dict(self._store.get(user_id, {}))
            current.pop("pending_claim", None)
            self._store[user_id] = current

    def clear(self, user_id: str) -> None:
        with self._lock:
            self._store.pop(user_id, None)

    def clear_all(self) -> None:
        with self._lock:
            self._store.clear()


memory = ConversationMemory()

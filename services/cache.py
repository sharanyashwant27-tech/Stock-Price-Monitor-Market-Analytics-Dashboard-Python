"""Simple thread-safe in-memory TTL cache for market data."""

from __future__ import annotations

import time
from threading import Lock
from typing import Any


class TTLCache:
    def __init__(self) -> None:
        self._store: dict[str, tuple[Any, float]] = {}
        self._lock = Lock()

    def get(self, key: str) -> Any | None:
        with self._lock:
            item = self._store.get(key)
            if item is None:
                return None
            value, expires = item
            if time.monotonic() >= expires:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: Any, ttl_seconds: float) -> None:
        with self._lock:
            self._store[key] = (value, time.monotonic() + ttl_seconds)

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def delete_prefix(self, prefix: str) -> None:
        with self._lock:
            for key in [k for k in self._store if k.startswith(prefix)]:
                del self._store[key]

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


# Shared process-wide cache (quotes / overview / history)
market_cache = TTLCache()

QUOTE_TTL = 45.0
OVERVIEW_TTL = 90.0
HISTORY_TTL = 180.0
SEARCH_TTL = 120.0

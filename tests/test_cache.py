"""TTL cache unit tests."""

from __future__ import annotations

import time

from services.cache import TTLCache


def test_ttl_cache_expires():
    cache = TTLCache()
    cache.set("a", 123, ttl_seconds=0.05)
    assert cache.get("a") == 123
    time.sleep(0.07)
    assert cache.get("a") is None


def test_ttl_cache_clear():
    cache = TTLCache()
    cache.set("x", "y", ttl_seconds=10)
    cache.clear()
    assert cache.get("x") is None

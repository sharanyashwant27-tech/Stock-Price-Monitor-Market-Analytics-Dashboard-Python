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


def test_ttl_cache_delete_and_prefix():
    cache = TTLCache()
    cache.set("market:overview", {"a": 1}, ttl_seconds=10)
    cache.set("market:indices", {"b": 2}, ttl_seconds=10)
    cache.set("quote:yfinance:0:AAPL", {"c": 3}, ttl_seconds=10)
    cache.delete("market:overview")
    assert cache.get("market:overview") is None
    assert cache.get("market:indices") == {"b": 2}
    cache.delete_prefix("market:")
    assert cache.get("market:indices") is None
    assert cache.get("quote:yfinance:0:AAPL") == {"c": 3}

"""HTTP client helpers for the Streamlit dashboard."""

from __future__ import annotations

import os
from typing import Any

import requests
import streamlit as st

API_BASE = os.getenv("API_BASE_URL", "http://127.0.0.1:8907/api/v1")
HEALTH_URL = os.getenv("API_HEALTH_URL", "http://127.0.0.1:8907/health")
TIMEOUT = 20

_session = requests.Session()
_session.headers.update({"Accept": "application/json"})


class APIError(Exception):
    def __init__(self, message: str, status_code: int | None = None) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _handle(response: requests.Response) -> Any:
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text)
        except Exception:  # noqa: BLE001
            detail = response.text
        raise APIError(str(detail), status_code=response.status_code)
    if response.status_code == 204:
        return None
    return response.json()


def api_get(path: str, params: dict | None = None) -> Any:
    response = _session.get(f"{API_BASE}{path}", params=params, timeout=TIMEOUT)
    return _handle(response)


def api_post(path: str, json: dict | None = None) -> Any:
    response = _session.post(f"{API_BASE}{path}", json=json, timeout=TIMEOUT)
    return _handle(response)


def api_patch(path: str, json: dict | None = None) -> Any:
    response = _session.patch(f"{API_BASE}{path}", json=json, timeout=TIMEOUT)
    return _handle(response)


def api_delete(path: str) -> Any:
    response = _session.delete(f"{API_BASE}{path}", timeout=TIMEOUT)
    return _handle(response)


@st.cache_data(ttl=30, show_spinner=False)
def cached_get(path: str, params: tuple[tuple[str, Any], ...] | None = None) -> Any:
    """Cached GET for read-mostly dashboard panels (30s TTL)."""
    param_dict = dict(params) if params else None
    return api_get(path, params=param_dict)


def cached_get_dict(path: str, params: dict | None = None) -> Any:
    """Convenience wrapper - converts params dict to a hashable tuple for cache."""
    frozen = tuple(sorted((params or {}).items())) if params else None
    return cached_get(path, frozen)


@st.cache_data(ttl=15, show_spinner=False)
def check_api_health() -> bool:
    try:
        response = _session.get(HEALTH_URL, timeout=3)
        return response.status_code == 200
    except Exception:  # noqa: BLE001
        return False


def show_api_error(exc: Exception) -> None:
    if isinstance(exc, APIError):
        st.error(f"API error ({exc.status_code}): {exc.message}")
    else:
        st.error(f"Request failed: {exc}")


def clear_api_cache() -> None:
    cached_get.clear()
    check_api_health.clear()

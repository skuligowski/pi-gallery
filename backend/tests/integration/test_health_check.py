"""health-check: the backend scenarios."""

from collections.abc import Callable

import httpx
from fastapi import FastAPI

from app.main import create_app


def test_when_a_client_sends_get_api_health_then_status_ok_and_version(
    client_for: Callable[[FastAPI], httpx.Client],
) -> None:
    """
    WHEN a client sends `GET /api/health`
    THEN the response has status 200 and the JSON body `{"status": "ok", "version": "0.1.0"}`
    """
    response = client_for(create_app()).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}


def test_when_a_client_sends_get_api_health_then_only_the_documented_fields(
    client_for: Callable[[FastAPI], httpx.Client],
) -> None:
    """
    WHEN a client sends `GET /api/health`
    THEN the JSON body has exactly the keys `status` and `version`
    """
    response = client_for(create_app()).get("/api/health")

    assert response.status_code == 200
    assert set(response.json()) == {"status", "version"}

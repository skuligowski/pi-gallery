"""access-control: routes need an allowed caller unless they are public."""

import re

from fastapi import APIRouter, HTTPException
from fastapi.testclient import TestClient

from app.access import require_caller
from app.main import create_app


def refuse() -> None:
    raise HTTPException(status_code=401)


def test_access_control_when_the_check_refuses_then_every_non_public_route_refuses() -> (
    None
):
    """
    WHEN a test adds a route the same way production routes are added, replaces the access check by one that refuses every caller, and calls every route in the generated contract except `GET /api/health`
    THEN every one of those calls gets status 401, and the added route's handler does not run
    """
    calls: list[str] = []
    router = APIRouter()

    @router.get("/api/probe/{item_id}")
    def probe(item_id: str) -> dict[str, str]:  # pyright: ignore[reportUnusedFunction]
        calls.append(item_id)
        return {"probed": item_id}

    app = create_app(extra_protected_routers=[router])
    app.dependency_overrides[require_caller] = refuse
    with TestClient(app) as client:
        checked = 0
        for path, methods in app.openapi()["paths"].items():
            for method in methods:
                if (method.upper(), path) == ("GET", "/api/health"):
                    continue
                url = re.sub(r"\{[^}]+\}", "sample", path)
                response = client.request(method.upper(), url)
                assert response.status_code == 401, f"{method.upper()} {path}"
                checked += 1

    assert checked > 0, "no route was checked"
    assert calls == []


def test_access_control_when_the_check_refuses_then_the_health_route_stays_open() -> (
    None
):
    """
    WHEN the access check is replaced in a test by one that refuses every caller, and a client sends `GET /api/health`
    THEN the response has status 200
    """
    app = create_app()
    app.dependency_overrides[require_caller] = refuse

    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200

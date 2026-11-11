"""access-control: every non-public route goes through require_caller."""

import re
from collections.abc import Callable

import httpx
from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.routing import APIRoute

from app.access import PUBLIC_ROUTES, require_caller
from app.main import create_app

REFUSAL = {"detail": "Not authenticated"}
ClientFor = Callable[[FastAPI], httpx.Client]


def refuse() -> None:
    raise HTTPException(status_code=401, detail="Not authenticated")


def build(
    client_for: ClientFor, calls: list[str], *, refusing: bool
) -> tuple[FastAPI, httpx.Client]:
    """An app with one extra route, added the way feature routers are added."""
    router = APIRouter()

    @router.get("/api/probe/{item_id}")
    def probe(item_id: str) -> dict[str, str]:  # pyright: ignore[reportUnusedFunction]
        calls.append(item_id)
        return {"probed": item_id}

    app = create_app(extra_protected_routers=[router])
    if refusing:
        app.dependency_overrides[require_caller] = refuse
    return app, client_for(app)


def test_when_the_check_refuses_then_every_non_public_route_refuses(
    client_for: ClientFor,
) -> None:
    """
    WHEN the access check is replaced in a test by one that refuses every caller, and the test calls every registered route that is not public (path parameters filled with sample values)
    THEN every one of those calls gets the refusal response, and no route handler runs
    """
    calls: list[str] = []
    app, client = build(client_for, calls, refusing=True)
    for route in app.routes:
        assert isinstance(route, APIRoute), (
            f"{route!r} is not an APIRoute, so it would not be checked"
        )
    routes = [
        r
        for r in app.routes
        if isinstance(r, APIRoute)
        and (frozenset(r.methods or ()), r.path) not in PUBLIC_ROUTES
    ]

    assert routes, "no non-public routes: the test would check nothing"
    for route in routes:
        # Structure: the route carries the check.
        assert any(d.call is require_caller for d in route.dependant.dependencies)
        # Behaviour: the check refuses it and the handler never runs.
        path = re.sub(r"\{[^}]+\}", "sample", route.path)
        for method in route.methods or ():
            response = client.request(method, path)
            assert response.status_code == 401, f"{method} {route.path}"
            assert response.json() == REFUSAL
    assert calls == []


def test_when_a_route_is_added_without_an_access_rule_then_it_refuses(
    client_for: ClientFor,
) -> None:
    """
    WHEN a test adds a new API route the same way production routes are added, without naming any access rule, and the access check refuses every caller
    THEN a call to that route gets the refusal response and its handler does not run
    """
    calls: list[str] = []
    _, client = build(client_for, calls, refusing=True)

    response = client.get("/api/probe/1")

    assert response.status_code == 401
    assert response.json() == REFUSAL
    assert calls == []


def test_when_the_real_check_runs_then_the_new_route_handler_runs(
    client_for: ClientFor,
) -> None:
    """
    WHEN a test adds a new API route the same way production routes are added, and calls it with the real access check
    THEN the route's handler runs and its response is returned
    """
    calls: list[str] = []
    _, client = build(client_for, calls, refusing=False)

    response = client.get("/api/probe/1")

    assert response.status_code == 200
    assert response.json() == {"probed": "1"}
    assert calls == ["1"]


def test_when_the_check_refuses_then_the_response_is_a_plain_401(
    client_for: ClientFor,
) -> None:
    """
    WHEN the access check refuses a caller of a non-public route
    THEN the response has status 401, the JSON body `{"detail": "Not authenticated"}` and no `WWW-Authenticate` header
    """
    _, client = build(client_for, [], refusing=True)

    response = client.get("/api/probe/1")

    assert response.status_code == 401
    assert response.json() == REFUSAL
    assert "www-authenticate" not in response.headers


def test_when_the_check_refuses_then_public_routes_still_answer(
    client_for: ClientFor,
) -> None:
    """
    WHEN the access check is replaced in a test by one that refuses every caller, and a client sends `GET /api/health` and `GET /api/does-not-exist`
    THEN they get 200 with the health body, and 404 with `{"detail": "Not Found"}`
    """
    _, client = build(client_for, [], refusing=True)
    assert PUBLIC_ROUTES == {(frozenset({"GET"}), "/api/health")}

    health = client.get("/api/health")
    missing = client.get("/api/does-not-exist")

    assert health.status_code == 200
    assert health.json() == {"status": "ok", "version": "0.1.0"}
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Not Found"}

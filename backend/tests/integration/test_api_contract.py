"""api-contract: the checks against the real app and the real committed file."""

from collections.abc import Callable

import httpx
import pytest
from fastapi import FastAPI

from app import contract
from app.main import create_app


def test_when_the_committed_contract_is_current_then_the_check_exits_0() -> None:
    """
    WHEN the committed `openapi.json` equals the contract generated from the code
    THEN the contract check exits 0
    """
    assert contract.default_path().is_file()
    assert contract.main(["--check"]) == 0


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_when_a_client_asks_for_documentation_then_404(
    path: str, client_for: Callable[[FastAPI], httpx.Client]
) -> None:
    """
    WHEN a client sends `GET /docs`, `GET /redoc` and `GET /openapi.json`
    THEN each response has status 404
    """
    response = client_for(create_app()).get(path)

    assert response.status_code == 404

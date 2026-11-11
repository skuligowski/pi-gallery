from collections.abc import Callable
from typing import cast

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture
def client_for() -> Callable[[FastAPI], httpx.Client]:
    """Test client for an app. Typed as httpx.Client, which TestClient extends:
    starlette only types it when httpx2 is installed, which this project doesn't use."""

    def make(app: FastAPI) -> httpx.Client:
        return cast("httpx.Client", TestClient(app))

    return make

"""health-check: the backend scenario."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_check_when_a_client_sends_get_api_health_then_status_ok_and_version() -> (
    None
):
    """
    WHEN a client sends `GET /api/health`
    THEN the response has status 200 and the JSON body `{"status": "ok", "version": "0.1.0"}`
    """
    with TestClient(create_app()) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}

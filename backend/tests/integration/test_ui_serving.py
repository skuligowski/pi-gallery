"""ui-serving: the backend serves the built UI next to the API."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

INDEX = "<html>the index</html>"
APP_JS = "console.log('app');"
SECRET = "secret-7f3a9c-do-not-serve"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    ui = tmp_path / "ui"
    (ui / "assets").mkdir(parents=True)
    (ui / "index.html").write_text(INDEX)
    (ui / "assets" / "app.js").write_text(APP_JS)
    monkeypatch.setenv("PI_GALLERY_UI_DIR", str(ui))
    with TestClient(create_app()) as client:
        yield client


def test_ui_serving_when_a_file_of_the_ui_is_requested_then_the_file_is_returned(
    client: TestClient,
) -> None:
    """
    WHEN the UI folder contains `assets/app.js` and a client sends `GET /assets/app.js`
    THEN the response has status 200 and the file's content
    """
    response = client.get("/assets/app.js")

    assert response.status_code == 200
    assert response.text == APP_JS


def test_ui_serving_when_an_address_of_the_ui_is_requested_then_index_html_is_returned(
    client: TestClient,
) -> None:
    """
    WHEN a client sends `GET /` and `GET /library/abc123`
    THEN both responses have status 200 and the content of `index.html`
    """
    for path in ("/", "/library/abc123"):
        response = client.get(path)

        assert response.status_code == 200, path
        assert response.text == INDEX, path


def test_ui_serving_when_an_asset_is_missing_then_status_404(
    client: TestClient,
) -> None:
    """
    WHEN a client sends `GET /assets/old.js`, and the UI folder has no such file
    THEN the response has status 404
    """
    assert client.get("/assets/old.js").status_code == 404


def test_ui_serving_when_an_api_path_is_unknown_then_404_json_and_health_stays_200(
    client: TestClient,
) -> None:
    """
    WHEN a UI folder is given and a client sends `GET /api/does-not-exist`
    THEN the response has status 404 and a JSON body, and `GET /api/health` still answers 200
    """
    unknown = client.get("/api/does-not-exist")

    assert unknown.status_code == 404
    assert unknown.headers["content-type"].startswith("application/json")
    assert client.get("/api/health").status_code == 200


def test_ui_serving_when_a_path_leads_outside_the_ui_folder_then_no_response_has_the_file(
    tmp_path: Path, client: TestClient
) -> None:
    """
    WHEN `secret.txt` exists next to the UI folder, the UI folder holds a link `assets/link.txt` to it, and a client sends `GET /..%2fsecret.txt`, `GET /%2e%2e/secret.txt` and `GET /assets/link.txt`
    THEN no response contains the content of `secret.txt`
    """
    secret = tmp_path / "secret.txt"
    secret.write_text(SECRET)
    (tmp_path / "ui" / "assets" / "link.txt").symlink_to(secret)

    for path in ("/..%2fsecret.txt", "/%2e%2e/secret.txt", "/assets/link.txt"):
        response = client.get(path)

        assert response.status_code < 500, path
        assert SECRET not in response.text, path

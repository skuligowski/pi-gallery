"""api-contract: generating and checking the contract file."""

import json
from pathlib import Path
from typing import Any

import pytest

from app import contract
from app.main import create_app

MESSAGE_NAMES_FIX = "scripts/contract.sh"


def test_when_the_file_differs_from_the_generated_contract_then_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """
    WHEN the file being checked differs from the generated contract (for example a copy with one field removed)
    THEN the contract check exits 1, and its message names the file and `scripts/contract.sh`
    """
    spec = create_app().openapi()
    del spec["components"]["schemas"]["Health"]["properties"]["version"]
    stale = tmp_path / "openapi.json"
    stale.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n")

    assert contract.main(["--check", "--path", str(stale)]) == 1
    output = capsys.readouterr()
    assert str(stale) in output.err + output.out
    assert MESSAGE_NAMES_FIX in output.err + output.out


def test_when_the_file_is_missing_then_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """
    WHEN the file being checked does not exist
    THEN the contract check exits 1, and its message names the file and `scripts/contract.sh`
    """
    missing = tmp_path / "openapi.json"

    assert contract.main(["--check", "--path", str(missing)]) == 1
    output = capsys.readouterr()
    assert str(missing) in output.err + output.out
    assert MESSAGE_NAMES_FIX in output.err + output.out


def test_when_the_contract_is_generated_twice_then_the_outputs_are_identical(
    tmp_path: Path,
) -> None:
    """
    WHEN the contract is generated twice from the same code
    THEN both outputs are byte-identical, with keys in a stable order and a trailing newline
    """
    first, second = tmp_path / "first.json", tmp_path / "second.json"

    assert contract.main(["--path", str(first)]) == 0
    assert contract.main(["--path", str(second)]) == 0

    assert first.read_bytes() == second.read_bytes()
    text = first.read_text()
    assert text.endswith("}\n")
    assert (
        text
        == json.dumps(json.loads(text), indent=2, sort_keys=True, ensure_ascii=False)
        + "\n"
    )


def test_when_every_body_is_checked_then_it_refers_to_a_named_schema() -> None:
    """
    WHEN the test walks every operation's request and response bodies in the generated contract
    THEN each JSON body schema is a reference to `components/schemas`, and the `GET /api/health` 200 response refers to a schema named `Health`
    """
    spec: dict[str, Any] = create_app().openapi()

    bodies: list[dict[str, Any]] = []
    for operations in spec["paths"].values():
        for operation in operations.values():
            request = operation.get("requestBody", {})
            responses = [r for r in operation.get("responses", {}).values()]
            for holder in [request, *responses]:
                json_body = holder.get("content", {}).get("application/json")
                if json_body is not None:
                    bodies.append(json_body["schema"])

    assert bodies, "no JSON bodies found: the test would check nothing"
    for schema in bodies:
        assert schema["$ref"].startswith("#/components/schemas/")
    health = spec["paths"]["/api/health"]["get"]["responses"]["200"]
    assert health["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/Health"
    }


def test_when_the_contract_is_generated_then_paths_are_exactly_api_health() -> None:
    """
    WHEN the contract is generated
    THEN its `paths` contain exactly `/api/health`
    """
    assert set(create_app().openapi()["paths"]) == {"/api/health"}

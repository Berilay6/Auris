"""Unit tests for auris.api.error_handlers: exceptions become the contract's error bodies (SCRUM-29)."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from auris.api.error_handlers import (
    MAX_MESSAGE_LENGTH,
    ApiError,
    describe_validation_errors,
    install_error_handlers,
)
from auris.api.main import create_app
from auris.api.schemas.errors import ERROR_CATALOG, build_error_body
from auris.domain import Intervention, TimeRange, UuidStr
from auris.storage.layout import DataLayout

VALID_ID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"


@pytest.fixture
def client() -> TestClient:
    """A small app with the handlers and one route per kind of error."""
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/raise/{code}")
    def raise_code(code: str) -> None:
        raise ApiError(code)

    @app.get("/isolated")
    def isolated() -> None:
        raise ApiError("ISOLATED_NODES", message="Two nodes cut off.", isolated_nodes=["1", "2"])

    @app.get("/folder/{scenario_id}")
    def folder(scenario_id: str) -> None:
        DataLayout("unused").scenario_dir(scenario_id)

    @app.get("/typed/{scenario_id}")
    def typed(scenario_id: UuidStr) -> dict[str, str]:
        return {"id": scenario_id}

    @app.post("/interventions")
    def interventions(body: Intervention) -> dict[str, bool]:
        return {"ok": True}

    @app.post("/time-range")
    def time_range(body: TimeRange) -> dict[str, bool]:
        return {"ok": True}

    return TestClient(app)


def intervention(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "interventionId": str(uuid.uuid4()),
        "interventionType": "LANE_CLOSURE_OR_ADDITION",
        "targetElementId": "-388696206#2",
        "params": {"laneCount": 1},
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize("code", sorted(ERROR_CATALOG))
def test_every_catalog_error_has_its_status_and_body(client: TestClient, code: str) -> None:
    response = client.get(f"/raise/{code}")
    assert response.status_code == ERROR_CATALOG[code].status
    assert response.json() == build_error_body(code).to_json_dict()


def test_api_error_keeps_message_and_isolated_nodes(client: TestClient) -> None:
    response = client.get("/isolated")
    assert response.status_code == 400
    assert response.json()["message"] == "Two nodes cut off."
    assert response.json()["isolatedNodes"] == ["1", "2"]


def test_unknown_code_is_a_programming_error() -> None:
    with pytest.raises(KeyError):
        ApiError("NO_SUCH_CODE")


@pytest.mark.parametrize(
    ("path", "body", "expected"),
    [
        (
            "/interventions",
            intervention(params={"laneCount": 99}),
            "params: laneCount must be between 1 and 6, got 99",
        ),
        ("/interventions", intervention(params={"laneCount": 1, "x": 1}), "params.x: Extra inputs"),
        ("/interventions", intervention(interventionType="BAD"), "interventionType: Input should"),
        ("/time-range", {"start": "22:00", "end": "00:00"}, "body: start 22:00:00 must be before"),
    ],
)
def test_bad_body_is_400_with_the_reason(
    client: TestClient, path: str, body: dict, expected: str
) -> None:
    response = client.post(path, json=body)
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "INVALID_REQUEST"
    assert data["failedCheck"] == "REQUEST_SCHEMA"
    assert data["isolatedNodes"] == []
    assert data["message"].startswith(expected)


def test_broken_json_is_400(client: TestClient) -> None:
    response = client.post(
        "/time-range", content=b"{bad", headers={"content-type": "application/json"}
    )
    assert response.status_code == 400
    assert response.json()["message"] == "body: JSON decode error"


# storage.md: InvalidIdError is caught at the API layer and answered with HTTP 400.
@pytest.mark.parametrize("path", ["/typed/NOT-A-UUID", "/folder/NOT-A-UUID"])
def test_bad_id_is_400(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_REQUEST"
    assert "id is not a UUID" in response.json()["message"]


def test_valid_request_is_not_touched(client: TestClient) -> None:
    assert client.get(f"/typed/{VALID_ID}").json() == {"id": VALID_ID}
    assert client.post("/interventions", json=intervention()).json() == {"ok": True}


def test_message_is_limited() -> None:
    errors = [{"type": "missing", "loc": ("body", f"f{i}"), "msg": "Field required"} for i in range(5)]
    assert describe_validation_errors(errors) == (
        "f0: Field required; f1: Field required; f2: Field required; and 2 more"
    )
    long = [{"type": "extra_forbidden", "loc": ("body", "k" * 5000), "msg": "Extra inputs"}]
    assert len(describe_validation_errors(long)) == MAX_MESSAGE_LENGTH


def test_docs_do_not_list_422(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    statuses = {
        status
        for path in schema["paths"].values()
        for operation in path.values()
        for status in operation["responses"]
    }
    assert statuses == {"200"}
    assert "HTTPValidationError" not in schema.get("components", {}).get("schemas", {})


# The real app uses the handlers, and GET /api/network answers with the catalogue texts.
@pytest.mark.parametrize("code", ["BASE_NETWORK_MISSING", "BASE_NETWORK_CORRUPT"])
def test_network_route_matches_the_catalog(auris_data_dir: Path, code: str) -> None:
    if code == "BASE_NETWORK_CORRUPT":
        folder = auris_data_dir / "base_network"
        folder.mkdir()
        (folder / "base.net.xml").write_text("<net/>", encoding="utf-8")
        (folder / "manifest.json").write_text("{}", encoding="utf-8")
    app = create_app()
    assert ApiError in app.exception_handlers
    with TestClient(app) as real_client:
        response = real_client.get("/api/network")
    assert response.status_code == ERROR_CATALOG[code].status
    assert response.json() == build_error_body(code).to_json_dict()

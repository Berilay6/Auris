"""Contract test: the endpoints and error codes the frontend relies on (SCRUM-29).

The table repeats section 1 of docs/api/openapi.md. If this test fails, the
contract changed: agree on it with the team, then update the document and this
table together.
"""

from __future__ import annotations

import pytest

from auris.api.main import create_app
from auris.api.schemas.errors import ERROR_CATALOG

SCENARIO = "/api/scenarios/{scenarioId}"

# (method, path) -> success status, error codes
CONTRACT: dict[tuple[str, str], tuple[int, set[str]]] = {
    ("get", "/api/health"): (200, set()),
    ("get", "/api/system/status"): (200, set()),
    ("get", "/api/network"): (200, {"BASE_NETWORK_MISSING", "BASE_NETWORK_CORRUPT"}),
    ("post", "/api/scenarios"): (201, {"INVALID_REQUEST"}),
    ("get", "/api/scenarios"): (200, set()),
    ("get", "/api/scenarios/active"): (200, {"INVALID_REQUEST", "NO_ACTIVE_SCENARIO"}),
    ("post", f"{SCENARIO}/activate"): (200, {"INVALID_REQUEST", "SCENARIO_NOT_FOUND"}),
    ("post", f"{SCENARIO}/interventions"): (
        201,
        {"INVALID_REQUEST", "INVALID_INTERVENTION", "SCENARIO_NOT_FOUND"},
    ),
    ("delete", f"{SCENARIO}/interventions/{{interventionId}}"): (
        200,
        {"INVALID_REQUEST", "SCENARIO_NOT_FOUND", "INTERVENTION_NOT_FOUND"},
    ),
    ("post", "/api/simulate"): (
        202,
        {
            "INVALID_REQUEST",
            "INVALID_INTERVENTION",
            "ISOLATED_NODES",
            "NETCONVERT_FAILED",
            "SCENARIO_NOT_FOUND",
            "DEMAND_NOT_READY",
            "BASE_NETWORK_MISSING",
            "BASE_NETWORK_CORRUPT",
            "DISK_LOW",
            "QUEUE_UNAVAILABLE",
            "CIRCUIT_BREAKER_OPEN",
        },
    ),
    ("get", "/api/jobs/{jobId}"): (200, {"INVALID_REQUEST", "JOB_NOT_FOUND"}),
    ("get", "/api/results/baseline"): (200, {"INVALID_REQUEST", "BASELINE_NOT_READY"}),
    ("get", "/api/results/{jobId}"): (
        200,
        {"INVALID_REQUEST", "JOB_NOT_FOUND", "RESULT_NOT_READY", "JOB_FAILED"},
    ),
}


@pytest.fixture(scope="module")
def paths() -> dict:
    return create_app().openapi()["paths"]


def test_endpoints(paths: dict) -> None:
    assert {(method, path) for path, item in paths.items() for method in item} == set(CONTRACT)


@pytest.mark.parametrize(("method", "path"), sorted(CONTRACT))
def test_statuses_and_error_codes(paths: dict, method: str, path: str) -> None:
    success, codes = CONTRACT[(method, path)]
    responses = paths[path][method]["responses"]
    errors = {str(ERROR_CATALOG[code].status) for code in codes}
    assert set(responses) == {str(success)} | errors
    if path == "/api/network":
        return  # its codes are only in the description; test_network_routes.py checks them
    documented = {
        code
        for status in errors
        for code in responses[status]["content"]["application/json"]["examples"]
    }
    assert documented == codes


def test_every_catalogue_error_belongs_to_an_endpoint() -> None:
    assert set().union(*(codes for _, codes in CONTRACT.values())) == set(ERROR_CATALOG)

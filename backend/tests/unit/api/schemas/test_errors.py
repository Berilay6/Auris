"""Unit tests for standardized API error schemas in auris.api.schemas.errors (SCRUM-31)."""

from __future__ import annotations

import re

import pytest
from pydantic import ValidationError

from auris.api.schemas.errors import (
    ERR_BASE_NETWORK_CORRUPT,
    ERR_BASE_NETWORK_MISSING,
    ERR_ISOLATED_NODES,
    ERROR_CATALOG,
    ApiErrorResponse,
    ValidationErrorResponse,
    build_error_body,
    error_responses,
)


def test_api_error_response_round_trip_and_strict_fields() -> None:
    err = ApiErrorResponse(
        code=ERR_BASE_NETWORK_MISSING,
        message="Base network is missing.",
        suggestion="Run bootstrap.",
    )
    payload = err.to_json_dict()
    assert payload == {
        "code": "BASE_NETWORK_MISSING",
        "message": "Base network is missing.",
        "suggestion": "Run bootstrap.",
    }
    assert ApiErrorResponse.model_validate(payload) == err

    minimal = ApiErrorResponse(code=ERR_BASE_NETWORK_CORRUPT, message="Checksum mismatch.")
    assert minimal.to_json_dict()["suggestion"] is None

    with pytest.raises(ValidationError):
        ApiErrorResponse.model_validate({"code": "X", "message": "Y", "unexpected": 1})


# --- Catalogue (SCRUM-29) ---------------------------------------------------------------


EXPECTED_STATUS = {
    "INVALID_REQUEST": 400,
    "INVALID_INTERVENTION": 400,
    "ISOLATED_NODES": 400,
    "NETCONVERT_FAILED": 400,
    "SCENARIO_NOT_FOUND": 404,
    "INTERVENTION_NOT_FOUND": 404,
    "JOB_NOT_FOUND": 404,
    "NO_ACTIVE_SCENARIO": 404,
    "BASELINE_NOT_READY": 404,
    "DEMAND_NOT_READY": 409,
    "RESULT_NOT_READY": 409,
    "JOB_FAILED": 409,
    "BASE_NETWORK_MISSING": 503,
    "BASE_NETWORK_CORRUPT": 503,
    "DISK_LOW": 503,
    "QUEUE_UNAVAILABLE": 503,
    "CIRCUIT_BREAKER_OPEN": 503,
}


# The codes are a contract with the frontend: a new, renamed or moved code must change this list.
def test_catalog_codes_and_statuses() -> None:
    assert {code: entry.status for code, entry in ERROR_CATALOG.items()} == EXPECTED_STATUS


@pytest.mark.parametrize("code", sorted(EXPECTED_STATUS))
def test_catalog_entry_builds_a_complete_body(code: str) -> None:
    entry = ERROR_CATALOG[code]
    assert re.fullmatch(r"[A-Z][A-Z0-9_]*", code)
    assert (entry.failed_check is not None) == (entry.status == 400)

    body = build_error_body(code).to_json_dict()
    assert body["code"] == code
    assert body["message"] and body["suggestion"]
    extra = {"failedCheck", "isolatedNodes"} if entry.status == 400 else set()
    assert set(body) == {"code", "message", "suggestion"} | extra


def test_isolated_nodes_body() -> None:
    body = build_error_body(ERR_ISOLATED_NODES, isolated_nodes=["42432847", "cluster_1_2"])
    assert body.to_json_dict() == {
        "code": "ISOLATED_NODES",
        "message": "The interventions cut off part of the network.",
        "suggestion": "Undo the intervention.",
        "failedCheck": "CONNECTIVITY",
        "isolatedNodes": ["42432847", "cluster_1_2"],
    }


def test_isolated_nodes_only_on_http_400() -> None:
    with pytest.raises(ValueError, match="isolatedNodes"):
        build_error_body(ERR_BASE_NETWORK_MISSING, isolated_nodes=["42432847"])


def test_error_responses_group_codes_by_status() -> None:
    responses = error_responses("ISOLATED_NODES", "NETCONVERT_FAILED", "DISK_LOW")
    assert set(responses) == {400, 503}
    assert responses[400]["model"] is ValidationErrorResponse
    assert responses[503]["model"] is ApiErrorResponse
    assert responses[400]["description"] == "`ISOLATED_NODES`, `NETCONVERT_FAILED`"
    examples = responses[400]["content"]["application/json"]["examples"]
    assert examples["NETCONVERT_FAILED"]["value"]["failedCheck"] == "NETCONVERT"

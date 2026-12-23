"""Standardized API error payload schemas and the error catalogue (SCRUM-29, SCRUM-31; HLD §3.7.3).

Every error body is flat: ``{code, message, suggestion}``. HTTP 400 bodies also
carry ``failedCheck`` and ``isolatedNodes``. The HTTP status says who can fix
the problem:

- 400: the request is wrong; the user changes it.
- 404: the requested thing does not exist; ``code`` says which one.
- 409: the request is fine, but the current state does not allow it.
- 503: the server is not ready; the user cannot fix it with another request.

``ERROR_CATALOG`` is the only place that maps a code to its status and texts.
docs/api/openapi.md lists the same codes and texts.

A failure while a simulation runs is not an HTTP error: the job becomes FAILED
and carries a ``JobError`` (HLD Figure 5).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from pydantic import Field

from auris.domain.base import DomainModel, ElementId

# 400: the request is wrong
ERR_INVALID_REQUEST = "INVALID_REQUEST"
ERR_INVALID_INTERVENTION = "INVALID_INTERVENTION"
ERR_ISOLATED_NODES = "ISOLATED_NODES"
ERR_NETCONVERT_FAILED = "NETCONVERT_FAILED"
# 404: the requested thing does not exist
ERR_SCENARIO_NOT_FOUND = "SCENARIO_NOT_FOUND"
ERR_INTERVENTION_NOT_FOUND = "INTERVENTION_NOT_FOUND"
ERR_JOB_NOT_FOUND = "JOB_NOT_FOUND"
ERR_NO_ACTIVE_SCENARIO = "NO_ACTIVE_SCENARIO"
ERR_BASELINE_NOT_READY = "BASELINE_NOT_READY"
# 409: the current state does not allow the request
ERR_DEMAND_NOT_READY = "DEMAND_NOT_READY"
ERR_RESULT_NOT_READY = "RESULT_NOT_READY"
ERR_JOB_FAILED = "JOB_FAILED"
# 503: the server is not ready
ERR_BASE_NETWORK_MISSING = "BASE_NETWORK_MISSING"
ERR_BASE_NETWORK_CORRUPT = "BASE_NETWORK_CORRUPT"
ERR_DISK_LOW = "DISK_LOW"
ERR_QUEUE_UNAVAILABLE = "QUEUE_UNAVAILABLE"
ERR_CIRCUIT_BREAKER_OPEN = "CIRCUIT_BREAKER_OPEN"


class FailedCheck(StrEnum):
    """The check that refused the request (HTTP 400 only)."""

    REQUEST_SCHEMA = "REQUEST_SCHEMA"  # wrong JSON, missing field, value out of range (R17)
    INTERVENTION = "INTERVENTION"  # the intervention does not fit the network
    CONNECTIVITY = "CONNECTIVITY"  # nodes are cut off from the network (R4)
    NETCONVERT = "NETCONVERT"  # netconvert could not rebuild the network


class ApiErrorResponse(DomainModel):
    """Flat error payload returned on 4xx/5xx domain and readiness failures."""

    code: str
    message: str
    suggestion: str | None = None


class ValidationErrorResponse(ApiErrorResponse):
    """HTTP 400 payload: also names the failed check and the nodes that were cut off."""

    failed_check: FailedCheck
    isolated_nodes: list[ElementId] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    """HTTP status and default texts of one error code."""

    status: int
    message: str
    suggestion: str
    failed_check: FailedCheck | None = None  # set exactly for HTTP 400


ERROR_CATALOG: dict[str, CatalogEntry] = {
    ERR_INVALID_REQUEST: CatalogEntry(
        400,
        "The request is not valid.",
        "Correct the request and send it again.",
        FailedCheck.REQUEST_SCHEMA,
    ),
    ERR_INVALID_INTERVENTION: CatalogEntry(
        400,
        "The intervention cannot be applied to the selected road or junction.",
        "Change or undo the intervention.",
        FailedCheck.INTERVENTION,
    ),
    ERR_ISOLATED_NODES: CatalogEntry(
        400,
        "The interventions cut off part of the network.",
        "Undo the intervention.",
        FailedCheck.CONNECTIVITY,
    ),
    ERR_NETCONVERT_FAILED: CatalogEntry(
        400,
        "The road network could not be rebuilt with these interventions.",
        "Undo the intervention.",
        FailedCheck.NETCONVERT,
    ),
    ERR_SCENARIO_NOT_FOUND: CatalogEntry(
        404, "The scenario does not exist.", "Select another scenario or create a new one."
    ),
    ERR_INTERVENTION_NOT_FOUND: CatalogEntry(
        404, "The scenario has no such intervention.", "Reload the scenario."
    ),
    ERR_JOB_NOT_FOUND: CatalogEntry(
        404, "The simulation job does not exist.", "Start a new simulation."
    ),
    ERR_NO_ACTIVE_SCENARIO: CatalogEntry(
        404, "There is no active scenario yet.", "Create a scenario."
    ),
    ERR_BASELINE_NOT_READY: CatalogEntry(
        404,
        "There is no baseline result for this time range.",
        "Run an empty scenario for this time range.",
    ),
    ERR_DEMAND_NOT_READY: CatalogEntry(
        409,
        "Traffic demand is not prepared for this time range.",
        "Select another time range or prepare the demand for this one.",
    ),
    ERR_RESULT_NOT_READY: CatalogEntry(
        409, "The simulation has not finished yet.", "Wait until the job is COMPLETED."
    ),
    ERR_JOB_FAILED: CatalogEntry(
        409,
        "The simulation failed, so it has no result.",
        "Read the error of the job and start the simulation again.",
    ),
    # Same texts as GET /api/network; frontend/src/constants/systemStatus.js shows the commands.
    ERR_BASE_NETWORK_MISSING: CatalogEntry(
        503,
        "Base network files are missing; map cannot be loaded.",
        "Run `python -m auris.cli.bootstrap_network` to initialize auris-data/base_network/.",
    ),
    ERR_BASE_NETWORK_CORRUPT: CatalogEntry(
        503,
        "Base network integrity check failed against manifest.json.",
        "Regenerate the base network with `python -m auris.cli.build_base_network --force`.",
    ),
    ERR_DISK_LOW: CatalogEntry(
        503,
        "Free disk space is too low to start a simulation.",
        "Free some disk space and try again.",
    ),
    ERR_QUEUE_UNAVAILABLE: CatalogEntry(
        503,
        "The simulation queue cannot be reached.",
        "Check that the broker and worker containers are running, then try again.",
    ),
    ERR_CIRCUIT_BREAKER_OPEN: CatalogEntry(
        503,
        "Simulations are paused after repeated failures.",
        "Check the worker logs before starting new simulations.",
    ),
}


def build_error_body(
    code: str,
    *,
    message: str | None = None,
    isolated_nodes: list[str] | None = None,
) -> ApiErrorResponse:
    """Build the body of a catalogue error; ``message`` replaces the default text."""
    entry = ERROR_CATALOG[code]
    text = message if message is not None else entry.message
    if entry.failed_check is None:
        if isolated_nodes:
            raise ValueError(f"{code} is not an HTTP 400 error and has no isolatedNodes")
        return ApiErrorResponse(code=code, message=text, suggestion=entry.suggestion)
    return ValidationErrorResponse(
        code=code,
        message=text,
        suggestion=entry.suggestion,
        failed_check=entry.failed_check,
        isolated_nodes=isolated_nodes or [],
    )


def error_responses(*codes: str) -> dict[int | str, dict[str, Any]]:
    """``responses=`` argument of a route: every error it can return, with an example each."""
    responses: dict[int | str, dict[str, Any]] = {}
    for code in codes:
        entry = ERROR_CATALOG[code]
        model = ApiErrorResponse if entry.failed_check is None else ValidationErrorResponse
        response = responses.setdefault(
            entry.status,
            {"model": model, "description": "", "content": {"application/json": {"examples": {}}}},
        )
        response["content"]["application/json"]["examples"][code] = {
            "summary": entry.message,
            "value": build_error_body(code).to_json_dict(),
        }
        names = response["content"]["application/json"]["examples"]
        response["description"] = ", ".join(f"`{name}`" for name in names)
    return responses

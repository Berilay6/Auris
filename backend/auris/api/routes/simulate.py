"""`POST /api/simulate`: put a simulation in the queue (SCRUM-29; HLD §3.7.3, R6, R7).

STUB: answers with fixed samples (``auris.api.samples``); no job is created.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body

from auris.api import samples
from auris.api.schemas.errors import (
    ERR_BASE_NETWORK_CORRUPT,
    ERR_BASE_NETWORK_MISSING,
    ERR_CIRCUIT_BREAKER_OPEN,
    ERR_DEMAND_NOT_READY,
    ERR_DISK_LOW,
    ERR_INVALID_INTERVENTION,
    ERR_INVALID_REQUEST,
    ERR_ISOLATED_NODES,
    ERR_NETCONVERT_FAILED,
    ERR_QUEUE_UNAVAILABLE,
    ERR_SCENARIO_NOT_FOUND,
    error_responses,
)
from auris.api.schemas.job import SimulateRequest, SimulateResponse

router = APIRouter(prefix="/api/simulate", tags=["simulation"])

SIMULATE_ERRORS = (
    ERR_INVALID_REQUEST,
    ERR_INVALID_INTERVENTION,
    ERR_ISOLATED_NODES,
    ERR_NETCONVERT_FAILED,
    ERR_SCENARIO_NOT_FOUND,
    ERR_DEMAND_NOT_READY,
    ERR_BASE_NETWORK_MISSING,
    ERR_BASE_NETWORK_CORRUPT,
    ERR_DISK_LOW,
    ERR_QUEUE_UNAVAILABLE,
    ERR_CIRCUIT_BREAKER_OPEN,
)

SimulateBody = Annotated[
    SimulateRequest,
    Body(
        openapi_examples={
            "morning peak": {"value": {"scenarioId": samples.SCENARIO_ID}},
            "other time range": {
                "value": {
                    "scenarioId": samples.SCENARIO_ID,
                    "timeRange": {"start": "11:00", "end": "13:00"},
                }
            },
            "empty scenario, another job is running": {
                "value": {"scenarioId": samples.OTHER_SCENARIO_ID}
            },
        }
    ),
]


@router.post(
    "",
    status_code=202,
    response_model=SimulateResponse,
    responses=error_responses(*SIMULATE_ERRORS),
    summary="Start a simulation; follow it with GET /api/jobs/{jobId}",
)
def start_simulation(body: SimulateBody) -> dict[str, object]:
    samples.raise_sample_error(samples.SCENARIO_ERROR_IDS, body.scenario_id, SIMULATE_ERRORS)
    is_other = body.scenario_id == samples.OTHER_SCENARIO_ID
    return SimulateResponse(
        job_id=samples.COMPLETED_JOB_ID,
        active_job_id=samples.RUNNING_JOB_ID if is_other else None,
        baseline_run=is_other or body.scenario_id == samples.NEW_SCENARIO_ID,
    ).to_json_dict()

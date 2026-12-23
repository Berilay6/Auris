"""Scenario endpoints `/api/scenarios` (SCRUM-29; HLD §3.2.3 "Senaryo", R3).

STUB: the routes check the request and answer with fixed samples
(``auris.api.samples``). Nothing is stored. Paths, bodies and error codes are
the contract of docs/api/openapi.md and stay the same when the real service
replaces the samples.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Body, Path, Query

from auris.api import samples
from auris.api.error_handlers import ApiError
from auris.api.schemas.errors import (
    ERR_INTERVENTION_NOT_FOUND,
    ERR_INVALID_INTERVENTION,
    ERR_INVALID_REQUEST,
    ERR_NO_ACTIVE_SCENARIO,
    ERR_SCENARIO_NOT_FOUND,
    error_responses,
)
from auris.api.schemas.intervention import InterventionCreateRequest
from auris.api.schemas.scenario import ScenarioCreateRequest, ScenarioListResponse
from auris.domain import Scenario, UuidStr

router = APIRouter(prefix="/api/scenarios", tags=["scenarios"])

ScenarioIdPath = Annotated[
    UuidStr, Path(alias="scenarioId", openapi_examples={"sample": {"value": samples.SCENARIO_ID}})
]
InterventionIdPath = Annotated[
    UuidStr,
    Path(alias="interventionId", openapi_examples={"sample": {"value": samples.INTERVENTION_ID}}),
]
InterventionBody = Annotated[
    InterventionCreateRequest,
    Body(
        openapi_examples={
            name: {"value": value} for name, value in samples.INTERVENTION_REQUESTS.items()
        }
    ),
]

ACTIVATE_ERRORS = (ERR_INVALID_REQUEST, ERR_SCENARIO_NOT_FOUND)
ADD_ERRORS = (ERR_INVALID_REQUEST, ERR_INVALID_INTERVENTION, ERR_SCENARIO_NOT_FOUND)
REMOVE_ERRORS = (ERR_INVALID_REQUEST, ERR_SCENARIO_NOT_FOUND, ERR_INTERVENTION_NOT_FOUND)


@router.post(
    "",
    status_code=201,
    response_model=Scenario,
    responses=error_responses(ERR_INVALID_REQUEST),
    summary="Create a scenario and make it active",
)
def create_scenario(body: ScenarioCreateRequest) -> dict[str, object]:
    return samples.sample_empty_scenario(
        samples.NEW_SCENARIO_ID, body.name, body.description
    ).to_json_dict()


@router.get("", response_model=ScenarioListResponse, summary="List the scenarios")
def list_scenarios() -> dict[str, object]:
    return ScenarioListResponse(
        active_scenario_id=samples.SCENARIO_ID,
        scenarios=[samples.sample_scenario(), samples.sample_empty_scenario()],
    ).to_json_dict()


@router.get(
    "/active",
    response_model=Scenario,
    responses=error_responses(ERR_INVALID_REQUEST, ERR_NO_ACTIVE_SCENARIO),
    summary="Read the active scenario",
)
def get_active_scenario(
    sample: Annotated[
        Literal["NO_ACTIVE_SCENARIO"] | None,
        Query(description="TEMPORARY, stub only: answer with this error instead."),
    ] = None,
) -> dict[str, object]:
    if sample is not None:
        raise ApiError(sample)
    return samples.sample_scenario().to_json_dict()


@router.post(
    "/{scenarioId}/activate",
    response_model=Scenario,
    responses=error_responses(*ACTIVATE_ERRORS),
    summary="Make a scenario the active one",
)
def activate_scenario(scenario_id: ScenarioIdPath) -> dict[str, object]:
    samples.raise_sample_error(samples.SCENARIO_ERROR_IDS, scenario_id, ACTIVATE_ERRORS)
    return samples.sample_scenario(scenario_id).to_json_dict()


@router.post(
    "/{scenarioId}/interventions",
    status_code=201,
    response_model=Scenario,
    responses=error_responses(*ADD_ERRORS),
    summary="Add an intervention; answers with the whole scenario",
)
def add_intervention(scenario_id: ScenarioIdPath, body: InterventionBody) -> dict[str, object]:
    samples.raise_sample_error(samples.SCENARIO_ERROR_IDS, scenario_id, ADD_ERRORS)
    scenario = samples.sample_scenario(scenario_id)
    added = body.to_intervention(samples.NEW_INTERVENTION_ID)
    scenario.interventions = [*scenario.interventions, added]
    return scenario.to_json_dict()


@router.delete(
    "/{scenarioId}/interventions/{interventionId}",
    response_model=Scenario,
    responses=error_responses(*REMOVE_ERRORS),
    summary="Remove an intervention; answers with the whole scenario",
)
def remove_intervention(
    scenario_id: ScenarioIdPath, intervention_id: InterventionIdPath
) -> dict[str, object]:
    samples.raise_sample_error(samples.SCENARIO_ERROR_IDS, scenario_id, REMOVE_ERRORS)
    samples.raise_sample_error(samples.INTERVENTION_ERROR_IDS, intervention_id, REMOVE_ERRORS)
    scenario = samples.sample_scenario(scenario_id)
    scenario.interventions = [
        item for item in scenario.interventions if item.intervention_id != intervention_id
    ]
    return scenario.to_json_dict()

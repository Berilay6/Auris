"""Unit tests for auris.api.schemas.scenario (SCRUM-29)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from auris.api.schemas.scenario import ScenarioCreateRequest, ScenarioListResponse
from auris.domain import Scenario, ScenarioType

SID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"


def scenario(**overrides: object) -> Scenario:
    data: dict[str, object] = {
        "scenario_id": SID,
        "name": "Lane closure test",
        "scenario_type": ScenarioType.INTERVENTION,
        "created_at": datetime(2026, 12, 23, 9, 0, tzinfo=UTC),
    }
    data.update(overrides)
    return Scenario(**data)


def test_description_is_optional() -> None:
    body = ScenarioCreateRequest.model_validate({"name": "Lane closure test"})
    assert body.to_json_dict() == {"name": "Lane closure test", "description": ""}


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"name": ""},
        {"name": "a" * 101},
        {"name": "a", "description": "a" * 1001},
        {"name": "a", "scenarioId": SID},  # ids are made by the server
        {"name": "a", "scenarioType": "BASELINE"},  # only the setup makes the baseline
    ],
)
def test_bad_create_request_refused(data: dict) -> None:
    with pytest.raises(ValidationError):
        ScenarioCreateRequest.model_validate(data)


# The request accepts exactly what the domain model accepts, up to the longest texts.
def test_limits_match_the_domain_model() -> None:
    body = ScenarioCreateRequest(name="a" * 100, description="b" * 1000)
    assert scenario(name=body.name, description=body.description).name == body.name
    for too_long in ({"name": "a" * 101}, {"description": "b" * 1001}):
        with pytest.raises(ValidationError):
            scenario(**too_long)


def test_list_response() -> None:
    assert ScenarioListResponse().to_json_dict() == {"activeScenarioId": None, "scenarios": []}
    data = ScenarioListResponse(active_scenario_id=SID, scenarios=[scenario()]).to_json_dict()
    assert data["activeScenarioId"] == SID
    assert data["scenarios"] == [scenario().to_json_dict()]

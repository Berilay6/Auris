"""Unit tests for auris.domain.scenario.

Uses the committed config/interventions.yaml (AURIS_CONFIG_DIR=/config in auris-tests).
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from auris.domain.intervention import Intervention
from auris.domain.scenario import Scenario, ScenarioType

SID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"
IID_1 = "8c1d2e3f-4a5b-4c6d-8e7f-9a0b1c2d3e4f"
IID_2 = "9d2e3f4a-5b6c-4d7e-8f9a-0b1c2d3e4f5a"


def intervention(iid: str = IID_1) -> dict:
    return {
        "interventionId": iid,
        "interventionType": "LANE_CLOSURE_OR_ADDITION",
        "targetElementId": "-388696206#2",
        "params": {"laneCount": 2},
    }


def scenario(**overrides: object) -> dict:
    data: dict[str, object] = {
        "scenarioId": SID,
        "name": "Lexington lane closure",
        "scenarioType": "INTERVENTION",
        "createdAt": "2026-12-09T07:00:00Z",
        "interventions": [intervention(IID_1), intervention(IID_2)],
    }
    data.update(overrides)
    return data


def test_roundtrip() -> None:
    item = Scenario.model_validate(scenario())
    data = item.to_json_dict()
    assert set(data) == {
        "scenarioId", "name", "description", "scenarioType", "createdAt", "interventions",
    }
    assert data["interventions"][0]["params"] == {"laneCount": 2}
    again = Scenario.model_validate(data)
    assert again == item
    assert isinstance(again.interventions[0], Intervention)


# The cart may be empty: before the first intervention and after the last is removed.
def test_empty_intervention_scenario_allowed() -> None:
    item = Scenario.model_validate(scenario(interventions=[]))
    assert item.interventions == []
    assert Scenario.model_validate(item.to_json_dict()) == item


def test_baseline_without_interventions() -> None:
    data = scenario(scenarioType="BASELINE", interventions=[])
    data.pop("interventions")
    item = Scenario.model_validate(data)
    assert item.scenario_type is ScenarioType.BASELINE
    assert Scenario.model_validate(item.to_json_dict()) == item


def test_baseline_with_intervention_refused() -> None:
    with pytest.raises(ValidationError, match="BASELINE"):
        Scenario.model_validate(scenario(scenarioType="BASELINE"))


def test_duplicate_intervention_ids_refused() -> None:
    with pytest.raises(ValidationError, match="not unique"):
        Scenario.model_validate(scenario(interventions=[intervention(), intervention()]))


# An invalid intervention makes the whole scenario invalid.
def test_invalid_intervention_refused() -> None:
    bad = {**intervention(), "params": {"laneCount": 99}}
    with pytest.raises(ValidationError, match="laneCount"):
        Scenario.model_validate(scenario(interventions=[bad]))


@pytest.mark.parametrize(
    "overrides",
    [
        {"scenarioId": "scenario-1"},
        {"name": ""},
        {"scenarioType": "MODIFIED"},
        {"createdAt": "2026-12-09T07:00:00"},
    ],
)
def test_bad_fields_refused(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        Scenario.model_validate(scenario(**overrides))


def test_find_intervention() -> None:
    item = Scenario.model_validate(scenario())
    found = item.find_intervention(IID_2)
    assert found is not None and found.intervention_id == IID_2
    assert item.find_intervention("8c1d2e3f-0000-4c6d-8e7f-9a0b1c2d3e4f") is None

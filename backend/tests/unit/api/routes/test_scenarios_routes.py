"""Unit tests for the stub scenario endpoints in auris.api.routes.scenarios (SCRUM-29)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from auris.api import samples
from auris.api.main import create_app
from auris.api.schemas.errors import ERROR_CATALOG
from auris.domain import Scenario

BASE = "/api/scenarios"
SCENARIO = f"{BASE}/{samples.SCENARIO_ID}"
LANE = samples.INTERVENTION_REQUESTS["LANE_CLOSURE_OR_ADDITION"]
ERROR_ID = {code: item_id for item_id, code in samples.SCENARIO_ERROR_IDS.items()}
MISSING_INTERVENTION = next(iter(samples.INTERVENTION_ERROR_IDS))


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def assert_error(response, code: str) -> None:
    assert response.status_code == ERROR_CATALOG[code].status
    assert response.json()["code"] == code


# --- Success ----------------------------------------------------------------------------


def test_create_scenario(client: TestClient) -> None:
    response = client.post(BASE, json={"name": "Night test", "description": "d"})
    assert response.status_code == 201
    scenario = Scenario.model_validate(response.json())
    assert (scenario.name, scenario.description) == ("Night test", "d")
    assert scenario.scenario_type == "INTERVENTION"
    assert scenario.interventions == []


def test_list_scenarios_marks_the_active_one(client: TestClient) -> None:
    response = client.get(BASE)
    assert response.status_code == 200
    data = response.json()
    ids = [item["scenarioId"] for item in data["scenarios"]]
    assert ids == [samples.SCENARIO_ID, samples.OTHER_SCENARIO_ID]
    assert data["activeScenarioId"] == samples.SCENARIO_ID


def test_active_scenario(client: TestClient) -> None:
    response = client.get(f"{BASE}/active")
    assert response.status_code == 200
    assert response.json() == samples.sample_scenario().to_json_dict()


def test_activate_answers_with_the_chosen_scenario(client: TestClient) -> None:
    response = client.post(f"{BASE}/{samples.OTHER_SCENARIO_ID}/activate")
    assert response.status_code == 200
    assert response.json()["scenarioId"] == samples.OTHER_SCENARIO_ID


@pytest.mark.parametrize("name", sorted(samples.INTERVENTION_REQUESTS))
def test_add_intervention_answers_with_the_whole_scenario(client: TestClient, name: str) -> None:
    response = client.post(f"{SCENARIO}/interventions", json=samples.INTERVENTION_REQUESTS[name])
    assert response.status_code == 201
    scenario = Scenario.model_validate(response.json())
    assert len(scenario.interventions) == 3
    assert scenario.interventions[-1].intervention_type == name
    assert scenario.interventions[-1].intervention_id == samples.NEW_INTERVENTION_ID


# HTTP 200 with a body, never 204: the frontend client cannot read an empty body.
def test_remove_intervention_answers_with_the_whole_scenario(client: TestClient) -> None:
    response = client.delete(f"{SCENARIO}/interventions/{samples.INTERVENTION_ID}")
    assert response.status_code == 200
    ids = [item["interventionId"] for item in response.json()["interventions"]]
    assert ids == [samples.OTHER_INTERVENTION_ID]


def test_stub_stores_nothing(client: TestClient, auris_data_dir: Path) -> None:
    client.post(BASE, json={"name": "Not stored"})
    client.post(f"{SCENARIO}/interventions", json=LANE)
    client.delete(f"{SCENARIO}/interventions/{samples.INTERVENTION_ID}")
    assert client.get(f"{BASE}/active").json() == samples.sample_scenario().to_json_dict()
    assert list(auris_data_dir.iterdir()) == []


# --- Errors -----------------------------------------------------------------------------


def test_no_active_scenario_sample(client: TestClient) -> None:
    assert_error(client.get(f"{BASE}/active?sample=NO_ACTIVE_SCENARIO"), "NO_ACTIVE_SCENARIO")


def test_missing_scenario(client: TestClient) -> None:
    missing = f"{BASE}/{ERROR_ID['SCENARIO_NOT_FOUND']}"
    assert_error(client.post(f"{missing}/activate"), "SCENARIO_NOT_FOUND")
    assert_error(client.post(f"{missing}/interventions", json=LANE), "SCENARIO_NOT_FOUND")
    response = client.delete(f"{missing}/interventions/{samples.INTERVENTION_ID}")
    assert_error(response, "SCENARIO_NOT_FOUND")


def test_intervention_errors(client: TestClient) -> None:
    refused = f"{BASE}/{ERROR_ID['INVALID_INTERVENTION']}/interventions"
    assert_error(client.post(refused, json=LANE), "INVALID_INTERVENTION")
    response = client.delete(f"{SCENARIO}/interventions/{MISSING_INTERVENTION}")
    assert_error(response, "INTERVENTION_NOT_FOUND")


# An error id of the simulate step is an ordinary scenario here.
def test_simulation_error_id_can_still_be_edited(client: TestClient) -> None:
    response = client.post(f"{BASE}/{ERROR_ID['ISOLATED_NODES']}/interventions", json=LANE)
    assert response.status_code == 201


@pytest.mark.parametrize(
    ("method", "path", "body", "reason"),
    [
        ("POST", BASE, {"name": ""}, "name: "),
        ("POST", BASE, None, "body: "),
        ("GET", f"{BASE}/active?sample=OTHER", None, "sample: "),
        ("POST", f"{BASE}/base/activate", None, "scenarioId: id is not a UUID"),
        ("POST", f"{SCENARIO}/interventions", {**LANE, "params": {"laneCount": 99}}, "params: "),
        ("DELETE", f"{SCENARIO}/interventions/1", None, "interventionId: id is not a UUID"),
    ],
)
def test_bad_request(
    client: TestClient, method: str, path: str, body: dict | None, reason: str
) -> None:
    response = client.request(method, path, json=body)
    assert_error(response, "INVALID_REQUEST")
    assert response.json()["message"].startswith(reason)

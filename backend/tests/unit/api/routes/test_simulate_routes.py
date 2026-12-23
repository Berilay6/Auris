"""Unit tests for the stub POST /api/simulate (SCRUM-29)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from auris.api import samples
from auris.api.main import create_app
from auris.api.schemas.errors import ERROR_CATALOG

URL = "/api/simulate"


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_simulation_is_accepted(client: TestClient, auris_data_dir: Path) -> None:
    response = client.post(URL, json={"scenarioId": samples.SCENARIO_ID})
    assert response.status_code == 202
    assert response.json() == {
        "jobId": samples.COMPLETED_JOB_ID,
        "status": "PENDING",
        "activeJobId": None,
        "baselineRun": False,
    }
    assert list(auris_data_dir.iterdir()) == []  # the stub creates no job


def test_empty_scenario_is_a_baseline_run_and_another_job_is_active(client: TestClient) -> None:
    data = client.post(URL, json={"scenarioId": samples.OTHER_SCENARIO_ID}).json()
    assert data["baselineRun"] is True
    assert data["activeJobId"] == samples.RUNNING_JOB_ID
    data = client.post(URL, json={"scenarioId": samples.NEW_SCENARIO_ID}).json()
    assert (data["baselineRun"], data["activeJobId"]) == (True, None)


# The path the UI takes: start, ask for the state, read the result.
def test_simulate_then_poll_then_read_the_result(client: TestClient) -> None:
    started = client.post(URL, json={"scenarioId": samples.SCENARIO_ID}).json()
    job = client.get(f"/api/jobs/{started['jobId']}").json()
    assert (job["status"], job["scenarioId"]) == ("COMPLETED", samples.SCENARIO_ID)
    result = client.get(f"/api/results/{started['jobId']}")
    assert result.status_code == 200
    assert result.json()["jobId"] == started["jobId"]


@pytest.mark.parametrize(("scenario_id", "code"), sorted(samples.SCENARIO_ERROR_IDS.items()))
def test_every_simulate_error(client: TestClient, scenario_id: str, code: str) -> None:
    response = client.post(URL, json={"scenarioId": scenario_id})
    assert response.status_code == ERROR_CATALOG[code].status
    data = response.json()
    assert data["code"] == code
    if code == "ISOLATED_NODES":
        assert data["failedCheck"] == "CONNECTIVITY"
        assert data["isolatedNodes"] == samples.ISOLATED_NODE_IDS


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (None, "body: "),
        ({}, "scenarioId: "),
        ({"scenarioId": "base"}, "scenarioId: id is not a UUID"),
        (
            {"scenarioId": samples.SCENARIO_ID, "timeRange": {"start": "22:00", "end": "00:00"}},
            "timeRange: start 22:00:00 must be before end 00:00:00",
        ),
    ],
)
def test_bad_request(client: TestClient, body: dict | None, reason: str) -> None:
    response = client.post(URL, json=body)
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_REQUEST"
    assert response.json()["message"].startswith(reason)

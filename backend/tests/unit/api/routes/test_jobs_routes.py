"""Unit tests for the stub GET /api/jobs/{jobId} (SCRUM-29)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from auris.api import samples
from auris.api.main import create_app

JOB_NOT_FOUND_ID = next(k for k, v in samples.JOB_ERROR_IDS.items() if v == "JOB_NOT_FOUND")


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.mark.parametrize(
    ("job_id", "status", "started", "finished"),
    [
        (samples.PENDING_JOB_ID, "PENDING", False, False),
        (samples.RUNNING_JOB_ID, "RUNNING", True, False),
        (samples.COMPLETED_JOB_ID, "COMPLETED", True, True),
        (samples.FAILED_JOB_ID, "FAILED", True, True),
    ],
)
def test_job_in_each_state(
    client: TestClient, job_id: str, status: str, started: bool, finished: bool
) -> None:
    response = client.get(f"/api/jobs/{job_id}")
    assert response.status_code == 200  # a FAILED job is not an HTTP error
    data = response.json()
    assert (data["jobId"], data["status"]) == (job_id, status)
    assert (data["startedAt"] is not None, data["finishedAt"] is not None) == (started, finished)
    if status == "FAILED":
        assert data["error"]["code"] == "SIMULATION_TIMEOUT"
    else:
        assert data["error"] is None


def test_missing_job(client: TestClient) -> None:
    response = client.get(f"/api/jobs/{JOB_NOT_FOUND_ID}")
    assert response.status_code == 404
    assert response.json()["code"] == "JOB_NOT_FOUND"


def test_bad_job_id(client: TestClient) -> None:
    response = client.get("/api/jobs/1")
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_REQUEST"
    assert response.json()["message"].startswith("jobId: id is not a UUID")

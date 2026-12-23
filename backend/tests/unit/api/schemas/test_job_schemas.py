"""Unit tests for auris.api.schemas.job (SCRUM-29)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from auris.api.schemas.job import JobStatusResponse, SimulateRequest, SimulateResponse
from auris.domain import JobError, JobStatus, SimulationJob, transition

SID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"
JID = "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b"
OTHER_JID = "6f7a8b9c-0d1e-4f2a-9b3c-4d5e6f7a8b9c"
SHA = "3b49d1128de67eab08bb9ca61330df1a1bf7702e7a25d7310035cc3d60a21818"
T0 = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)


def test_simulate_uses_the_morning_peak_by_default() -> None:
    body = SimulateRequest.model_validate({"scenarioId": SID})
    assert body.to_json_dict()["timeRange"] == {"start": "07:00:00", "end": "09:00:00"}


def test_simulate_accepts_short_clock_times() -> None:
    data = {"scenarioId": SID, "timeRange": {"start": "11:00", "end": "13:00"}}
    body = SimulateRequest.model_validate(data)
    assert body.to_json_dict()["timeRange"] == {"start": "11:00:00", "end": "13:00:00"}


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"scenarioId": "base"},
        {"scenarioId": SID.upper()},
        {"scenarioId": SID, "timeRange": "peak_am"},
        {"scenarioId": SID, "timeRange": {"start": "22:00", "end": "00:00"}},  # crosses midnight
        {"scenarioId": SID, "seed": 1},
    ],
)
def test_bad_simulate_request_refused(data: dict) -> None:
    with pytest.raises(ValidationError):
        SimulateRequest.model_validate(data)


def test_simulate_response() -> None:
    assert SimulateResponse(job_id=JID).to_json_dict() == {
        "jobId": JID,
        "status": "PENDING",
        "activeJobId": None,
        "baselineRun": False,
    }
    data = SimulateResponse(job_id=JID, active_job_id=OTHER_JID, baseline_run=True).to_json_dict()
    assert (data["activeJobId"], data["baselineRun"]) == (OTHER_JID, True)
    with pytest.raises(ValidationError):  # a new job is always PENDING
        SimulateResponse(job_id=JID, status=JobStatus.RUNNING)


def test_job_status_of_each_state() -> None:
    job = SimulationJob(job_id=JID, scenario_id=SID, created_at=T0, base_network_sha256=SHA)
    assert JobStatusResponse.from_job(job).to_json_dict() == {
        "jobId": JID,
        "scenarioId": SID,
        "status": "PENDING",
        "createdAt": "2026-12-23T09:00:00Z",
        "startedAt": None,
        "finishedAt": None,
        "error": None,
    }

    running = transition(job, JobStatus.RUNNING, now=T0 + timedelta(seconds=2))
    data = JobStatusResponse.from_job(running).to_json_dict()
    assert (data["status"], data["startedAt"]) == ("RUNNING", "2026-12-23T09:00:02Z")

    error = JobError(code="SIMULATION_TIMEOUT", message="The run took longer than 180 seconds.")
    failed = transition(running, JobStatus.FAILED, error=error, now=T0 + timedelta(seconds=182))
    data = JobStatusResponse.from_job(failed).to_json_dict()
    assert data["finishedAt"] == "2026-12-23T09:03:02Z"
    assert data["error"] == {
        "code": "SIMULATION_TIMEOUT",
        "message": "The run took longer than 180 seconds.",
    }

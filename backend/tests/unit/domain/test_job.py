"""Unit tests for auris.domain.job.

Uses the committed config/interventions.yaml (AURIS_CONFIG_DIR=/config in auris-tests).
"""

from __future__ import annotations

import itertools
from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from auris.domain.job import (
    ALLOWED_TRANSITIONS,
    InvalidTransitionError,
    JobError,
    JobStatus,
    SimulationJob,
    transition,
)

JID = "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b"
SID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"
SHA = "3b49d1128de67eab08bb9ca61330df1a1bf7702e7a25d7310035cc3d60a21818"
T0 = datetime(2026, 12, 9, 7, 0, tzinfo=UTC)
T1 = T0 + timedelta(seconds=5)
T2 = T0 + timedelta(seconds=120)
ERROR = JobError(code="SUMO_TIMEOUT", message="sumo did not finish in 180 s")

PENDING, RUNNING, COMPLETED, FAILED = (
    JobStatus.PENDING,
    JobStatus.RUNNING,
    JobStatus.COMPLETED,
    JobStatus.FAILED,
)


def job_data(**overrides: object) -> dict:
    data: dict[str, object] = {
        "jobId": JID,
        "scenarioId": SID,
        "createdAt": "2026-12-09T07:00:00Z",
        "timeRange": {"start": "07:00:00", "end": "09:00:00"},
        "interventions": [
            {
                "interventionId": "8c1d2e3f-4a5b-4c6d-8e7f-9a0b1c2d3e4f",
                "interventionType": "ONE_WAY_CONVERSION",
                "targetElementId": "-388696206#2",
                "params": {},
            }
        ],
        "baseNetworkSha256": SHA,
    }
    data.update(overrides)
    return data


def pending() -> SimulationJob:
    return SimulationJob.model_validate(job_data())


def job_in(status: JobStatus) -> SimulationJob:
    """A valid job in the given status, reached through transition()."""
    job = pending()
    if status is PENDING:
        return job
    job = transition(job, RUNNING, now=T1)
    if status is RUNNING:
        return job
    return transition(job, status, now=T2, error=ERROR if status is FAILED else None)


# --- Model ------------------------------------------------------------------------------


def test_new_job_is_pending() -> None:
    job = pending()
    assert job.status is PENDING
    assert job.started_at is None and job.finished_at is None and job.error is None


def test_json_names() -> None:
    assert set(pending().to_json_dict()) == {
        "jobId", "scenarioId", "status", "createdAt", "startedAt", "finishedAt", "error",
        "timeRange", "interventions", "baseNetworkSha256",
    }


# Every state round-trips through JSON (job.json).
@pytest.mark.parametrize("status", list(JobStatus))
def test_roundtrip(status: JobStatus) -> None:
    job = job_in(status)
    data = job.to_json_dict()
    assert data["status"] == status.value
    assert SimulationJob.model_validate(data) == job


def test_status_written_as_upper_case_text() -> None:
    assert pending().to_json_dict()["status"] == "PENDING"


# A job read from a file must have timestamps and error that match its status.
@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "PENDING", "startedAt": "2026-12-09T07:00:05Z"},
        {"status": "RUNNING"},
        {"status": "RUNNING", "startedAt": "2026-12-09T07:00:05Z", "finishedAt": "2026-12-09T07:02:00Z"},
        {"status": "COMPLETED", "startedAt": "2026-12-09T07:00:05Z"},
        {"status": "FAILED", "startedAt": "2026-12-09T07:00:05Z", "finishedAt": "2026-12-09T07:02:00Z"},
        {
            "status": "COMPLETED",
            "startedAt": "2026-12-09T07:00:05Z",
            "finishedAt": "2026-12-09T07:02:00Z",
            "error": {"code": "X", "message": "y"},
        },
        {"status": "RUNNING", "startedAt": "2026-12-09T06:59:00Z"},  # before createdAt
        {
            "status": "COMPLETED",
            "startedAt": "2026-12-09T07:02:00Z",
            "finishedAt": "2026-12-09T07:00:05Z",
        },
        {"status": "REJECTED"},  # HTTP 400 is not a job state
        {"baseNetworkSha256": "abc"},
        {"scenarioId": "scenario-1"},
    ],
)
def test_inconsistent_job_refused(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        SimulationJob.model_validate(job_data(**overrides))


@pytest.mark.parametrize("code", ["sumo_timeout", "", "1ABC", "A B"])
def test_bad_error_code_refused(code: str) -> None:
    with pytest.raises(ValidationError):
        JobError(code=code, message="m")


# --- transition() -------------------------------------------------------------------


def test_allowed_transitions_match_figure_5() -> None:
    assert {s: set(t) for s, t in ALLOWED_TRANSITIONS.items()} == {
        PENDING: {RUNNING},
        RUNNING: {COMPLETED, FAILED},
        COMPLETED: set(),
        FAILED: set(),
    }


def test_start_sets_started_at() -> None:
    job = pending()
    running = transition(job, RUNNING, now=T1)
    assert running.status is RUNNING
    assert running.started_at == T1 and running.finished_at is None
    assert job.status is PENDING  # the original is not changed


def test_complete_sets_finished_at() -> None:
    done = transition(job_in(RUNNING), COMPLETED, now=T2)
    assert (done.status, done.started_at, done.finished_at, done.error) == (COMPLETED, T1, T2, None)


def test_fail_sets_finished_at_and_error() -> None:
    failed = transition(job_in(RUNNING), FAILED, error=ERROR, now=T2)
    assert (failed.status, failed.finished_at, failed.error) == (FAILED, T2, ERROR)


def test_now_is_stored_in_utc() -> None:
    istanbul = timezone(timedelta(hours=3))
    running = transition(pending(), RUNNING, now=datetime(2026, 12, 9, 10, 0, 5, tzinfo=istanbul))
    assert running.started_at == T1
    assert running.to_json_dict()["startedAt"] == "2026-12-09T07:00:05Z"


def test_now_defaults_to_current_time() -> None:
    before = datetime.now(UTC)
    running = transition(pending(), RUNNING)
    assert running.started_at is not None and running.started_at >= before


def test_status_given_as_text() -> None:
    assert transition(pending(), "RUNNING", now=T1).status is RUNNING


# Every move that Figure 5 does not draw is refused, including the two in the task.
INVALID = [
    (old, new)
    for old, new in itertools.product(JobStatus, JobStatus)
    if new not in ALLOWED_TRANSITIONS[old]
]


@pytest.mark.parametrize(("old", "new"), INVALID, ids=[f"{o}->{n}" for o, n in INVALID])
def test_invalid_transitions(old: JobStatus, new: JobStatus) -> None:
    job = job_in(old)
    error = ERROR if new is FAILED else None
    with pytest.raises(InvalidTransitionError):
        transition(job, new, error=error, now=T2)


def test_task_examples_refused() -> None:
    assert (COMPLETED, RUNNING) in INVALID
    assert (PENDING, COMPLETED) in INVALID
    assert (PENDING, FAILED) in INVALID


def test_invalid_transition_is_value_error() -> None:
    assert issubclass(InvalidTransitionError, ValueError)


def test_fail_without_error_refused() -> None:
    with pytest.raises(ValueError, match="error"):
        transition(job_in(RUNNING), FAILED, now=T2)


def test_error_on_success_refused() -> None:
    with pytest.raises(ValueError, match="error"):
        transition(job_in(RUNNING), COMPLETED, error=ERROR, now=T2)


def test_naive_now_refused() -> None:
    with pytest.raises(ValueError, match="time zone"):
        transition(pending(), RUNNING, now=datetime(2026, 12, 9, 7, 0, 5))


def test_now_before_created_refused() -> None:
    with pytest.raises(ValueError, match="before createdAt"):
        transition(pending(), RUNNING, now=T0 - timedelta(seconds=1))

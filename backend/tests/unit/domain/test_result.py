"""Unit tests for auris.domain.result."""

from __future__ import annotations

import math
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from auris.domain.job import JobError, JobStatus, SimulationJob, transition
from auris.domain.result import (
    Alert,
    AlertSeverity,
    MetricResult,
    ResultNotAllowedError,
    ensure_result_allowed,
)

JID = "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b"
OTHER_JID = "6f7a8b9c-0d1e-4f2a-9b3c-4d5e6f7a8b9c"
SID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"
AID_1 = "1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"
AID_2 = "2b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e"
SHA = "3b49d1128de67eab08bb9ca61330df1a1bf7702e7a25d7310035cc3d60a21818"
T0 = datetime(2026, 12, 9, 7, 0, tzinfo=UTC)


def alert(aid: str = AID_1, **overrides: object) -> dict:
    data: dict[str, object] = {
        "alertId": aid,
        "targetNodeId": "cluster_1_2",
        "delayRatio": 1.35,
        "severity": "WARNING",
    }
    data.update(overrides)
    return data


def result(**overrides: object) -> dict:
    data: dict[str, object] = {
        "jobId": JID,
        "generatedAt": "2026-12-09T07:03:00Z",
        "totalTravelTime": 152340.5,
        "averageDelay": 28.0,
        "densityMap": {"-388696206#2": 12.5, "458180187#0": None},
        "alerts": [alert(AID_1), alert(AID_2, severity="CRITICAL", delayRatio=2.1)],
    }
    data.update(overrides)
    return data


def job_in(status: JobStatus) -> SimulationJob:
    job = SimulationJob(job_id=JID, scenario_id=SID, created_at=T0, base_network_sha256=SHA)
    if status is JobStatus.PENDING:
        return job
    job = transition(job, JobStatus.RUNNING, now=T0)
    if status is JobStatus.RUNNING:
        return job
    error = JobError(code="SUMO_FAILED", message="m") if status is JobStatus.FAILED else None
    return transition(job, status, error=error, now=T0)


# --- Models -----------------------------------------------------------------------------


def test_roundtrip() -> None:
    item = MetricResult.model_validate(result())
    data = item.to_json_dict()
    assert set(data) == {
        "jobId", "generatedAt", "totalTravelTime", "averageDelay", "densityMap", "alerts",
    }
    assert set(data["alerts"][0]) == {"alertId", "targetNodeId", "delayRatio", "severity"}
    assert MetricResult.model_validate(data) == item


# Edges without data keep None ("no data"), not 0; edge ids are dictionary keys as they are.
def test_density_map_keeps_missing_values() -> None:
    data = MetricResult.model_validate(result()).to_json_dict()
    assert data["densityMap"] == {"-388696206#2": 12.5, "458180187#0": None}


def test_result_without_alerts() -> None:
    item = MetricResult.model_validate(result(alerts=[], densityMap={}))
    assert item.alerts == [] and item.density_map == {}


def test_alert_roundtrip() -> None:
    item = Alert.model_validate(alert())
    assert item.severity is AlertSeverity.WARNING
    assert Alert.model_validate(item.to_json_dict()) == item


@pytest.mark.parametrize(
    "overrides",
    [
        {"totalTravelTime": -1},
        {"averageDelay": math.nan},
        {"densityMap": {"e1": math.inf}},
        {"densityMap": {"e1": -0.5}},
        {"jobId": "job-1"},
        {"generatedAt": "2026-12-09T07:03:00"},
        {"alerts": [alert(), alert()]},  # duplicate ids
    ],
)
def test_bad_result_refused(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        MetricResult.model_validate(result(**overrides))


@pytest.mark.parametrize(
    "overrides",
    [{"severity": "INFO"}, {"delayRatio": -0.1}, {"targetNodeId": ""}, {"alertId": "1"}],
)
def test_bad_alert_refused(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        Alert.model_validate(alert(**overrides))


# --- 1 -> 0..1 rule -------------------------------------------------------------------


def test_completed_job_may_have_its_result() -> None:
    ensure_result_allowed(job_in(JobStatus.COMPLETED), MetricResult.model_validate(result()))


@pytest.mark.parametrize("status", [JobStatus.PENDING, JobStatus.RUNNING, JobStatus.FAILED])
def test_unfinished_or_failed_job_has_no_result(status: JobStatus) -> None:
    with pytest.raises(ResultNotAllowedError, match="only a COMPLETED job"):
        ensure_result_allowed(job_in(status), MetricResult.model_validate(result()))


def test_result_of_another_job_refused() -> None:
    with pytest.raises(ResultNotAllowedError, match="belongs to job"):
        ensure_result_allowed(
            job_in(JobStatus.COMPLETED), MetricResult.model_validate(result(jobId=OTHER_JID))
        )

"""Unit tests for auris.storage.job_store (SCRUM-26).

Every test uses DataLayout(tmp_path), never the real auris-data folder.
Intervention limits come from the committed config/interventions.yaml
(AURIS_CONFIG_DIR=/config in auris-tests).
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

import pytest

from auris.core.errors import NotFoundError
from auris.domain import (
    JOB_FILE,
    Intervention,
    InvalidTransitionError,
    JobError,
    JobStatus,
    Scenario,
    ScenarioType,
    SimulationJob,
    TimeRange,
)
from auris.storage import atomic
from auris.storage.job_store import JobStore
from auris.storage.layout import DataLayout, InvalidIdError

T0 = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)
T1 = T0 + timedelta(seconds=5)
T2 = T0 + timedelta(seconds=90)
SHA = "3b49d1128de67eab08bb9ca61330df1a1bf7702e7a25d7310035cc3d60a21818"
UNKNOWN_ID = "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b"
ERROR = JobError(code="SUMO_TIMEOUT", message="sumo did not finish in 180 s")
PENDING, RUNNING, COMPLETED, FAILED = (
    JobStatus.PENDING,
    JobStatus.RUNNING,
    JobStatus.COMPLETED,
    JobStatus.FAILED,
)


@pytest.fixture
def layout(tmp_path: Path) -> DataLayout:
    return DataLayout(tmp_path)


@pytest.fixture
def store(layout: DataLayout) -> JobStore:
    return JobStore(layout)


def scenario(*interventions: Intervention) -> Scenario:
    return Scenario(
        scenario_id=str(uuid.uuid4()),
        name="Lexington lane closure",
        scenario_type=ScenarioType.INTERVENTION,
        created_at=T0,
        interventions=list(interventions),
    )


def one_way() -> Intervention:
    return Intervention.model_validate(
        {
            "interventionId": str(uuid.uuid4()),
            "interventionType": "ONE_WAY_CONVERSION",
            "targetElementId": "-388696206#2",
            "params": {},
        }
    )


def read_file(layout: DataLayout, job_id: str) -> str:
    return (layout.job_dir(job_id) / JOB_FILE).read_text(encoding="utf-8")


def job_in(store: JobStore, status: JobStatus, *, now: datetime = T0) -> SimulationJob:
    """A stored job in ``status``, reached through update_status()."""
    job = store.create(scenario(), base_network_sha256=SHA, now=now)
    if status is PENDING:
        return job
    job = store.update_status(job.job_id, RUNNING, now=now + timedelta(seconds=1))
    if status is RUNNING:
        return job
    error = ERROR if status is FAILED else None
    return store.update_status(job.job_id, status, error=error, now=now + timedelta(seconds=2))


# --------------------------------------------------------------------------- create


# A new job is PENDING, has a new id and keeps the audit copy of its inputs.
def test_create_pending_with_audit_copy(store: JobStore, layout: DataLayout) -> None:
    item = one_way()
    source = scenario(item)
    job = store.create(
        source,
        base_network_sha256=SHA,
        time_range=TimeRange(start=time(16, 0), end=time(18, 0)),
        now=T0,
    )
    assert uuid.UUID(job.job_id).version == 4
    assert job.status is PENDING
    assert job.scenario_id == source.scenario_id
    assert job.interventions == [item]
    assert job.base_network_sha256 == SHA
    assert job.started_at is None and job.finished_at is None
    data = json.loads(read_file(layout, job.job_id))
    assert data == job.to_json_dict()
    assert data["timeRange"] == {"start": "16:00:00", "end": "18:00:00"}
    assert data["createdAt"] == "2026-12-23T09:00:00Z"


# Without a time range the morning peak 07:00-09:00 is used (R7).
def test_create_default_time_range(store: JobStore) -> None:
    job = store.create(scenario(), base_network_sha256=SHA)
    assert job.time_range == TimeRange()


# An empty scenario can be queued; the API decides how to answer it (HLD §3.7.3).
def test_create_from_empty_scenario(store: JobStore) -> None:
    assert store.create(scenario(), base_network_sha256=SHA).interventions == []


# Changing the scenario later does not change the job's audit copy.
def test_audit_copy_is_independent(store: JobStore) -> None:
    source = scenario(one_way())
    job = store.create(source, base_network_sha256=SHA)
    source.interventions = []
    assert len(store.get(job.job_id).interventions) == 1


# A bad base network sha256 is refused and nothing is written.
def test_create_rejects_bad_sha(store: JobStore, layout: DataLayout) -> None:
    with pytest.raises(ValueError):
        store.create(scenario(), base_network_sha256="abc")
    assert not layout.jobs_dir().exists()


# --------------------------------------------------------------------------- status changes


# The whole life cycle PENDING -> RUNNING -> COMPLETED is stored with its timestamps.
def test_life_cycle_completed(store: JobStore) -> None:
    job = store.create(scenario(), base_network_sha256=SHA, now=T0)
    running = store.update_status(job.job_id, RUNNING, now=T1)
    assert running.started_at == T1
    done = store.update_status(job.job_id, COMPLETED, now=T2)
    assert (done.status, done.started_at, done.finished_at) == (COMPLETED, T1, T2)
    assert store.get(job.job_id) == done


# A failed job keeps its error.
def test_life_cycle_failed(store: JobStore) -> None:
    job = job_in(store, FAILED)
    loaded = store.get(job.job_id)
    assert loaded.status is FAILED
    assert loaded.error == ERROR


# Moves that HLD Figure 5 does not allow are refused and the file is unchanged.
@pytest.mark.parametrize(
    ("start", "target"),
    [
        (PENDING, COMPLETED),
        (PENDING, FAILED),
        (PENDING, PENDING),
        (RUNNING, PENDING),
        (COMPLETED, RUNNING),
        (COMPLETED, FAILED),
        (FAILED, RUNNING),
        (FAILED, COMPLETED),
    ],
)
def test_invalid_transition(
    store: JobStore, layout: DataLayout, start: JobStatus, target: JobStatus
) -> None:
    job = job_in(store, start)
    before = read_file(layout, job.job_id)
    error = ERROR if target is FAILED else None
    with pytest.raises(InvalidTransitionError):
        store.update_status(job.job_id, target, error=error)
    assert read_file(layout, job.job_id) == before


# FAILED needs an error, and other moves must not give one; the file is unchanged.
def test_error_must_match_status(store: JobStore, layout: DataLayout) -> None:
    job = job_in(store, RUNNING)
    before = read_file(layout, job.job_id)
    with pytest.raises(ValueError):
        store.update_status(job.job_id, FAILED)
    with pytest.raises(ValueError):
        store.update_status(job.job_id, COMPLETED, error=ERROR)
    assert read_file(layout, job.job_id) == before


# --------------------------------------------------------------------------- unknown and bad ids


# Unknown jobs raise NotFoundError (HTTP 404 at the API).
@pytest.mark.parametrize(
    "call",
    [lambda s: s.get(UNKNOWN_ID), lambda s: s.update_status(UNKNOWN_ID, RUNNING)],
    ids=["get", "update_status"],
)
def test_unknown_job(store: JobStore, call) -> None:
    with pytest.raises(NotFoundError) as info:
        call(store)
    assert (info.value.kind, info.value.item_id) == ("job", UNKNOWN_ID)


# A job folder without job.json (for example a manual SUMO run) is not a job.
def test_folder_without_file_is_not_found(store: JobStore, layout: DataLayout) -> None:
    layout.job_dir(UNKNOWN_ID).mkdir(parents=True)
    with pytest.raises(NotFoundError):
        store.get(UNKNOWN_ID)


# Bad ids stay a bad request (InvalidIdError, HTTP 400).
@pytest.mark.parametrize("bad_id", ["../x", "abc", UNKNOWN_ID.upper()])
def test_bad_id(store: JobStore, bad_id: str) -> None:
    with pytest.raises(InvalidIdError):
        store.get(bad_id)


# --------------------------------------------------------------------------- interrupted writes


# If a status write is cut off, the old job.json stays complete and no temp file is left.
def test_interrupted_write_keeps_old_file(
    store: JobStore, layout: DataLayout, monkeypatch: pytest.MonkeyPatch
) -> None:
    job = store.create(scenario(), base_network_sha256=SHA)
    before = read_file(layout, job.job_id)

    def broken_replace(src, dst) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(atomic.os, "replace", broken_replace)
    with pytest.raises(OSError):
        store.update_status(job.job_id, RUNNING)
    monkeypatch.undo()

    assert read_file(layout, job.job_id) == before
    assert [p.name for p in layout.job_dir(job.job_id).iterdir()] == [JOB_FILE]
    assert store.get(job.job_id).status is PENDING


# --------------------------------------------------------------------------- listing


# Jobs are listed oldest first; other entries in jobs/ are skipped.
def test_list_all(store: JobStore, layout: DataLayout) -> None:
    later = job_in(store, PENDING, now=T0 + timedelta(minutes=5))
    earlier = job_in(store, COMPLETED, now=T0)
    (layout.jobs_dir() / ".gitkeep").write_text("")
    (layout.jobs_dir() / "notes").mkdir()
    (layout.job_dir(UNKNOWN_ID) / "logs").mkdir(parents=True)
    assert [j.job_id for j in store.list_all()] == [earlier.job_id, later.job_id]


# Without a jobs folder there are no jobs.
def test_list_empty(store: JobStore) -> None:
    assert store.list_all() == []
    assert store.get_running_or_pending() == []


# Only RUNNING and PENDING jobs are active; several can be active at once.
def test_get_running_or_pending(store: JobStore) -> None:
    job_in(store, COMPLETED, now=T0)
    job_in(store, FAILED, now=T0 + timedelta(minutes=1))
    running = job_in(store, RUNNING, now=T0 + timedelta(minutes=2))
    waiting = job_in(store, PENDING, now=T0 + timedelta(minutes=3))
    assert [j.job_id for j in store.get_running_or_pending()] == [running.job_id, waiting.job_id]


# When every job has finished, nothing is active.
def test_no_active_jobs_when_all_finished(store: JobStore) -> None:
    job_in(store, COMPLETED)
    job_in(store, FAILED)
    assert store.get_running_or_pending() == []

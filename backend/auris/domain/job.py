"""Simulation job model and its state machine.

HLD Figure 4 "Simülasyon İşi Kaydı" (jobs/<jobId>/job.json) and Figure 5
(job life cycle), Analysis Report §4.3 (SimulationJob).

States: PENDING -> RUNNING -> COMPLETED | FAILED. Nothing else is allowed.
A request refused by the validation gate (HTTP 400) is not a job state: no
job is created. A job waiting in the queue when the system stops stays
PENDING and is queued again (HLD §3.7.2); its job.json keeps everything
needed for that.

Audit (HLD §3.5.5, TH6): a job keeps a copy of the scenario's interventions
and the time range at the moment it was triggered, and the sha256 of the base
network, so a result can always be traced back to its inputs.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated

from pydantic import Field, StringConstraints, model_validator

from auris.domain.base import DomainModel, Sha256Hex, UtcDatetime, UuidStr, utc_now
from auris.domain.demand import TimeRange
from auris.domain.intervention import Intervention


class JobStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


# HLD Figure 5. COMPLETED and FAILED are final.
ALLOWED_TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.PENDING: frozenset({JobStatus.RUNNING}),
    JobStatus.RUNNING: frozenset({JobStatus.COMPLETED, JobStatus.FAILED}),
    JobStatus.COMPLETED: frozenset(),
    JobStatus.FAILED: frozenset(),
}


class InvalidTransitionError(ValueError):
    """Raised by transition() for a state change that HLD Figure 5 does not allow."""


# Machine-readable error code, for example "SUMO_TIMEOUT".
ErrorCode = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9_]*$")]


class JobError(DomainModel):
    """Short summary of why a job failed. No user data (KVKK, HLD §3.5.4)."""

    code: ErrorCode
    message: str = Field(min_length=1, max_length=2000)


class SimulationJob(DomainModel):
    """One simulation run (one job.json file)."""

    job_id: UuidStr
    scenario_id: UuidStr
    status: JobStatus = JobStatus.PENDING
    created_at: UtcDatetime
    started_at: UtcDatetime | None = None
    finished_at: UtcDatetime | None = None
    error: JobError | None = None
    # Audit copy, taken when the job is created.
    time_range: TimeRange = Field(default_factory=TimeRange)
    interventions: list[Intervention] = Field(default_factory=list)
    base_network_sha256: Sha256Hex

    @model_validator(mode="after")
    def _state_is_consistent(self) -> SimulationJob:
        _check_state(self)
        return self


def _check_state(job: SimulationJob) -> None:
    """Timestamps and error must match the status."""
    status = job.status
    started = job.started_at is not None
    finished = job.finished_at is not None
    if status is JobStatus.PENDING and (started or finished):
        raise ValueError("a PENDING job has no startedAt or finishedAt")
    if status is JobStatus.RUNNING and (not started or finished):
        raise ValueError("a RUNNING job has startedAt and no finishedAt")
    if status in (JobStatus.COMPLETED, JobStatus.FAILED) and not (started and finished):
        raise ValueError(f"a {status.value} job has startedAt and finishedAt")
    if (status is JobStatus.FAILED) != (job.error is not None):
        raise ValueError("error is set if and only if the job is FAILED")
    if job.started_at is not None and job.started_at < job.created_at:
        raise ValueError("startedAt is before createdAt")
    if job.finished_at is not None and job.started_at is not None:
        if job.finished_at < job.started_at:
            raise ValueError("finishedAt is before startedAt")


def transition(
    job: SimulationJob,
    new_status: JobStatus,
    *,
    error: JobError | None = None,
    now: datetime | None = None,
) -> SimulationJob:
    """Return a copy of ``job`` in ``new_status``; ``job`` itself is not changed.

    Sets startedAt when the job starts RUNNING and finishedAt when it ends.
    A move to FAILED needs ``error``; other moves must not give one.
    ``now`` (UTC) is for tests; it defaults to the current time.

    Raises InvalidTransitionError for a move HLD Figure 5 does not allow, and
    ValueError for a missing or unexpected error.
    """
    new_status = JobStatus(new_status)
    if new_status not in ALLOWED_TRANSITIONS[job.status]:
        raise InvalidTransitionError(
            f"job {job.job_id}: {job.status.value} -> {new_status.value} is not allowed"
        )
    if (new_status is JobStatus.FAILED) != (error is not None):
        raise ValueError("give error exactly when the new status is FAILED")
    moment = now if now is not None else utc_now()
    if moment.tzinfo is None:
        raise ValueError("now must have a time zone")
    moment = moment.astimezone(UTC)

    update: dict[str, object] = {"status": new_status}
    if new_status is JobStatus.RUNNING:
        update["started_at"] = moment
    else:
        update["finished_at"] = moment
        update["error"] = error
    # model_copy keeps the audit copy as it was stored: it is not checked again
    # against today's interventions.yaml. The state rules are checked here.
    new_job = job.model_copy(update=update)
    _check_state(new_job)
    return new_job

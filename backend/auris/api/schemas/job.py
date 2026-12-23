"""Schemas for `POST /api/simulate` and `GET /api/jobs/{jobId}` (SCRUM-29; HLD §3.6.1, R6, R7)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from auris.domain.base import DomainModel, UtcDatetime, UuidStr
from auris.domain.demand import TimeRange
from auris.domain.job import JobError, JobStatus, SimulationJob


class SimulateRequest(DomainModel):
    """Body of `POST /api/simulate`. Without ``timeRange`` the morning peak 07:00-09:00 is used (R7)."""

    scenario_id: UuidStr
    time_range: TimeRange = Field(default_factory=TimeRange)


class SimulateResponse(DomainModel):
    """HTTP 202 body: the job is in the queue (HLD §3.7.3).

    ``active_job_id`` is the job that was already waiting or running when this
    one was added, or None. ``baseline_run`` is True when the scenario is
    empty, so the run repeats the baseline.
    """

    job_id: UuidStr
    status: Literal[JobStatus.PENDING] = JobStatus.PENDING
    active_job_id: UuidStr | None = None
    baseline_run: bool = False


class JobStatusResponse(DomainModel):
    """Body of `GET /api/jobs/{jobId}`: the part of the job record the UI polls.

    The audit copy (interventions, base network sha256) stays on the server.
    """

    job_id: UuidStr
    scenario_id: UuidStr
    status: JobStatus
    created_at: UtcDatetime
    started_at: UtcDatetime | None = None
    finished_at: UtcDatetime | None = None
    error: JobError | None = None

    @classmethod
    def from_job(cls, job: SimulationJob) -> JobStatusResponse:
        return cls(
            job_id=job.job_id,
            scenario_id=job.scenario_id,
            status=job.status,
            created_at=job.created_at,
            started_at=job.started_at,
            finished_at=job.finished_at,
            error=job.error,
        )

"""Job store: jobs/<job_id>/job.json (SCRUM-26).

HLD MK5, §3.4.1: no database; a job is always read by its known id. No locks
are used: one process changes a job at a time.

Who writes (HLD §3.4.4, SCRUM-26 decision): the API (AS2) creates job.json in
PENDING when it queues a run, so the job can be read and re-queued (HLD
§3.7.2) before the worker picks it up. From then on only the worker (AS5)
changes it, with update_status(). AS6 reads it. Other files in the job folder
(inputs, logs, SUMO output) belong to the worker.

Status changes go only through auris.domain.transition (HLD Figure 5), which
also sets startedAt and finishedAt. Ids are made here with uuid4; every write
goes through atomic_write_json.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

from auris.core.errors import NotFoundError
from auris.domain import (
    JOB_FILE,
    JobError,
    JobStatus,
    Scenario,
    SimulationJob,
    TimeRange,
    transition,
    utc_now,
)
from auris.storage.atomic import atomic_write_json
from auris.storage.layout import DataLayout, InvalidIdError

_ACTIVE_STATUSES = (JobStatus.RUNNING, JobStatus.PENDING)


class JobStore:
    """Reads and writes job.json files under <root>/jobs/."""

    def __init__(self, layout: DataLayout) -> None:
        self._layout = layout

    # ------------------------------------------------------------------ written by the API (AS2)

    def create(
        self,
        scenario: Scenario,
        *,
        base_network_sha256: str,
        time_range: TimeRange | None = None,
        now: datetime | None = None,
    ) -> SimulationJob:
        """Create a PENDING job for ``scenario`` with a new id.

        The job keeps an audit copy (HLD §3.5.5): the scenario's interventions
        as they are now, the time range (default 07:00-09:00) and the sha256 of
        the base network the run will use. ``now`` (with a time zone) is for tests.
        """
        job = SimulationJob(
            job_id=str(uuid.uuid4()),
            scenario_id=scenario.scenario_id,
            created_at=now if now is not None else utc_now(),
            time_range=time_range if time_range is not None else TimeRange(),
            interventions=list(scenario.interventions),
            base_network_sha256=base_network_sha256,
        )
        self._write(job)
        return job

    # ------------------------------------------------------------------ written by the worker (AS5)

    def update_status(
        self,
        job_id: str,
        new_status: JobStatus,
        *,
        error: JobError | None = None,
        now: datetime | None = None,
    ) -> SimulationJob:
        """Move the job to ``new_status`` and return it.

        Raises NotFoundError for an unknown job, InvalidTransitionError for a
        move HLD Figure 5 does not allow, ValueError when ``error`` is missing
        for FAILED or given otherwise. The file is unchanged when it raises.
        """
        job = transition(self.get(job_id), new_status, error=error, now=now)
        self._write(job)
        return job

    # ------------------------------------------------------------------ read (AS2, AS6)

    def get(self, job_id: str) -> SimulationJob:
        """Return the job. NotFoundError if it does not exist, InvalidIdError for a bad id."""
        try:
            text = self._file(job_id).read_text(encoding="utf-8")
        except FileNotFoundError:
            raise NotFoundError("job", job_id) from None
        return SimulationJob.model_validate(json.loads(text))

    def list_all(self) -> list[SimulationJob]:
        """All jobs, oldest first.

        Skips unfinished atomic writes, names that are not job ids and job
        folders without job.json (for example a manual SUMO run).
        """
        area = self._layout.jobs_dir()
        if not area.is_dir():
            return []
        jobs: list[SimulationJob] = []
        for entry in area.iterdir():
            if entry.name.startswith(".") or entry.name.endswith(".tmp") or not entry.is_dir():
                continue
            try:
                jobs.append(self.get(entry.name))
            except (InvalidIdError, NotFoundError):
                continue
        jobs.sort(key=lambda item: (item.created_at, item.job_id))
        return jobs

    def get_running_or_pending(self) -> list[SimulationJob]:
        """Jobs that are RUNNING or PENDING, oldest first; empty when none.

        For HLD §3.7.3: a new run requested while one is going on is still
        queued, and the answer tells the user that a job is already active.
        Several jobs can be active: one RUNNING and others PENDING in the queue.
        """
        return [job for job in self.list_all() if job.status in _ACTIVE_STATUSES]

    # ------------------------------------------------------------------ helpers

    def _file(self, job_id: str) -> Path:
        return self._layout.job_dir(job_id) / JOB_FILE

    def _write(self, job: SimulationJob) -> None:
        atomic_write_json(self._file(job.job_id), job.to_json_dict())

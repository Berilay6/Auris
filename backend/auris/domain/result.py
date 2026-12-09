"""Result models: MetricResult, Alert.

HLD Figure 4 "Metrik Sonucu" (results/<jobId>/metrics.json) with the alert
list embedded, and Analysis Report §4.3 (SimulationResult, Alert).

A job has at most one result, and only a COMPLETED job has one (HLD Figure 4:
SimulationJob 1 -> 0..1 MetricResult). Check this with ensure_result_allowed()
before a result is stored or served.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import Field, model_validator

from auris.domain.base import DomainModel, ElementId, UtcDatetime, UuidStr
from auris.domain.job import JobStatus, SimulationJob

NonNegative = Annotated[float, Field(ge=0)]


class AlertSeverity(StrEnum):
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class Alert(DomainModel):
    """A rule-based bottleneck warning (R10, screen S5)."""

    alert_id: UuidStr
    target_node_id: ElementId
    delay_ratio: NonNegative  # delay after the intervention / baseline delay
    severity: AlertSeverity


class MetricResult(DomainModel):
    """Metrics of one completed job (one metrics.json file).

    ``total_travel_time`` and ``average_delay`` are in seconds.
    ``density_map`` maps an edge id to its density. None means the edge had no
    data in the run (SUMO leaves the value out); it is not the same as 0.
    """

    job_id: UuidStr
    generated_at: UtcDatetime
    total_travel_time: NonNegative
    average_delay: NonNegative
    density_map: dict[ElementId, NonNegative | None] = Field(default_factory=dict)
    alerts: list[Alert] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_alert_ids(self) -> MetricResult:
        ids = [alert.alert_id for alert in self.alerts]
        if len(set(ids)) != len(ids):
            raise ValueError("alert ids are not unique")
        return self


class ResultNotAllowedError(ValueError):
    """Raised when a result does not belong to the job or the job is not COMPLETED."""


def ensure_result_allowed(job: SimulationJob, result: MetricResult) -> None:
    """Check the 1 -> 0..1 rule: only a COMPLETED job has a result, and it is its own."""
    if result.job_id != job.job_id:
        raise ResultNotAllowedError(
            f"result belongs to job {result.job_id}, not to job {job.job_id}"
        )
    if job.status is not JobStatus.COMPLETED:
        raise ResultNotAllowedError(
            f"job {job.job_id} is {job.status.value}; only a COMPLETED job has a result"
        )

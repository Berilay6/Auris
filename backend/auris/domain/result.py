"""Result models: MetricResult, ResultComparison, ResultWarning, Alert.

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
from auris.domain.demand import TimeRange
from auris.domain.job import ErrorCode, JobStatus, SimulationJob

NonNegative = Annotated[float, Field(ge=0)]

# Metric value per network element. None: the element had no data in the run.
MetricMap = dict[ElementId, NonNegative | None]


class AlertSeverity(StrEnum):
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class Alert(DomainModel):
    """A rule-based bottleneck warning (R10, screen S5)."""

    alert_id: UuidStr
    target_node_id: ElementId
    delay_ratio: NonNegative  # delay after the intervention / baseline delay
    severity: AlertSeverity


class ResultComparison(DomainModel):
    """Change against the baseline run of the same time range, in percent (R9).

    12.5 means 12.5 % more than the baseline, a negative value means less.
    None means the change cannot be given, for example the baseline value is 0.
    """

    baseline_job_id: UuidStr
    total_travel_time_change_pct: float | None = None
    average_delay_change_pct: float | None = None


class ResultWarning(DomainModel):
    """A limit of the run the user must know about, for example vehicles without a route.

    Unlike an Alert it is about the whole run, not about one junction
    (HLD §3.6.3 convergence, §3.7.3 unrouted demand).
    """

    code: ErrorCode
    message: str = Field(min_length=1, max_length=2000)


class MetricResult(DomainModel):
    """Metrics of one completed job (one metrics.json file).

    ``time_range`` is copied from the job, because ``jobs/`` is cleaned up
    while results are kept (HLD §3.4.4).

    Units: ``total_travel_time``, ``average_delay`` and ``node_delay_map`` in
    seconds, ``density_map`` in vehicles/km, ``speed_map`` in km/h,
    ``volume_map`` in vehicles over the time range, ``queue_length_map`` in
    vehicles (mean over the time range). The first three maps use edge ids as
    keys, the ``node_*`` and ``queue_*`` maps junction ids.

    Missing data is never 0. A None value inside a map means that element had
    no data in the run. None instead of a whole map means the metric was not
    calculated. ``comparison`` is None when there is no baseline result for the
    same time range.
    """

    job_id: UuidStr
    generated_at: UtcDatetime
    time_range: TimeRange
    total_travel_time: NonNegative
    average_delay: NonNegative
    density_map: MetricMap = Field(default_factory=dict)
    speed_map: MetricMap | None = None
    volume_map: MetricMap | None = None
    node_delay_map: MetricMap | None = None
    queue_length_map: MetricMap | None = None
    comparison: ResultComparison | None = None
    alerts: list[Alert] = Field(default_factory=list)
    warnings: list[ResultWarning] = Field(default_factory=list)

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

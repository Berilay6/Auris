"""Domain models of Auris: HLD Figure 4, Analysis Report §4.3.

In-memory entities only (HLD MK5). The stores in auris.storage read and write
them; API schemas build on them. Example:

    from auris.domain import JobStatus, SimulationJob, transition

    job = transition(job, JobStatus.RUNNING)
    atomic_write_json(layout.job_dir(job.job_id) / JOB_FILE, job.to_json_dict())
"""

from auris.domain.base import DomainModel, ElementId, Sha256Hex, UtcDatetime, UuidStr, utc_now
from auris.domain.demand import DemandProfile, TimeRange
from auris.domain.intervention import (
    PARAMS_MODEL,
    TARGET_KIND,
    BypassParams,
    Intervention,
    InterventionLimits,
    InterventionType,
    JunctionConversionParams,
    LaneChangeParams,
    OneWayParams,
    RoadTypeSpeedParams,
    SlipLaneParams,
    TargetKind,
    get_limits,
    load_limits,
)
from auris.domain.job import (
    ALLOWED_TRANSITIONS,
    InvalidTransitionError,
    JobError,
    JobStatus,
    SimulationJob,
    transition,
)
from auris.domain.network import (
    BASE_NETWORK_FILE,
    BaseNetwork,
    Edge,
    JunctionType,
    Node,
    kmh_to_ms,
    ms_to_kmh,
)
from auris.domain.result import (
    Alert,
    AlertSeverity,
    MetricResult,
    ResultComparison,
    ResultNotAllowedError,
    ResultWarning,
    ensure_result_allowed,
)
from auris.domain.scenario import Scenario, ScenarioType

# File names inside the data folders (HLD Figure 4). Build paths with DataLayout.
SCENARIO_FILE = "scenario.json"  # scenarios/<scenarioId>/
JOB_FILE = "job.json"  # jobs/<jobId>/
METRICS_FILE = "metrics.json"  # results/<jobId>/

__all__ = [
    "ALLOWED_TRANSITIONS",
    "BASE_NETWORK_FILE",
    "JOB_FILE",
    "METRICS_FILE",
    "PARAMS_MODEL",
    "SCENARIO_FILE",
    "TARGET_KIND",
    "Alert",
    "AlertSeverity",
    "BaseNetwork",
    "BypassParams",
    "DemandProfile",
    "DomainModel",
    "Edge",
    "ElementId",
    "Intervention",
    "InterventionLimits",
    "InterventionType",
    "InvalidTransitionError",
    "JobError",
    "JobStatus",
    "JunctionConversionParams",
    "JunctionType",
    "LaneChangeParams",
    "MetricResult",
    "Node",
    "OneWayParams",
    "ResultComparison",
    "ResultNotAllowedError",
    "ResultWarning",
    "RoadTypeSpeedParams",
    "Scenario",
    "ScenarioType",
    "Sha256Hex",
    "SimulationJob",
    "SlipLaneParams",
    "TargetKind",
    "TimeRange",
    "UtcDatetime",
    "UuidStr",
    "ensure_result_allowed",
    "get_limits",
    "kmh_to_ms",
    "load_limits",
    "ms_to_kmh",
    "transition",
    "utc_now",
]

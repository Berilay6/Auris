"""Fixed sample data of the stub endpoints (SCRUM-29).

TEMPORARY: the scenario, simulate, job and result routes answer with these
samples until the real services exist. Nothing is stored and SUMO is never
started: a scenario created with POST is not in the next GET.

To try an error, send one of the special ids below. An id names its error by
its last digits: HTTP status + a running number, for example ``...404001``.
Any other valid id gives the success answer. Delete this module together with
the last stub route.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from auris.api.error_handlers import ApiError
from auris.api.schemas.errors import (
    ERR_BASE_NETWORK_CORRUPT,
    ERR_BASE_NETWORK_MISSING,
    ERR_CIRCUIT_BREAKER_OPEN,
    ERR_DEMAND_NOT_READY,
    ERR_DISK_LOW,
    ERR_INTERVENTION_NOT_FOUND,
    ERR_INVALID_INTERVENTION,
    ERR_ISOLATED_NODES,
    ERR_JOB_FAILED,
    ERR_JOB_NOT_FOUND,
    ERR_NETCONVERT_FAILED,
    ERR_QUEUE_UNAVAILABLE,
    ERR_RESULT_NOT_READY,
    ERR_SCENARIO_NOT_FOUND,
)
from auris.domain import (
    Alert,
    AlertSeverity,
    Intervention,
    JobError,
    JobStatus,
    MetricResult,
    ResultComparison,
    ResultWarning,
    Scenario,
    ScenarioType,
    SimulationJob,
    TimeRange,
    transition,
)

SCENARIO_ID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"
OTHER_SCENARIO_ID = "4a3b0d2f-8c5e-4f3b-8a2d-1e9f7b6c5d4e"
NEW_SCENARIO_ID = "5b4c1e30-9d6f-4a4c-9b3e-2fa08c7d6e5f"
INTERVENTION_ID = "1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"
OTHER_INTERVENTION_ID = "2b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e"
NEW_INTERVENTION_ID = "3c4d5e6f-7a8b-4c9d-8e1f-2a3b4c5d6e7f"
COMPLETED_JOB_ID = "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b"
BASELINE_JOB_ID = "6f7a8b9c-0d1e-4f2a-9b3c-4d5e6f7a8b9c"
ALERT_ID = "7a8b9c0d-1e2f-4a3b-8c4d-5e6f7a8b9c0d"

_ERROR_ID_PREFIX = "00000000-0000-4000-8000-000000"

# Special scenario ids -> the error they cause, on the routes that can return it.
SCENARIO_ERROR_IDS: dict[str, str] = {
    _ERROR_ID_PREFIX + "400001": ERR_ISOLATED_NODES,
    _ERROR_ID_PREFIX + "400002": ERR_NETCONVERT_FAILED,
    _ERROR_ID_PREFIX + "400003": ERR_INVALID_INTERVENTION,
    _ERROR_ID_PREFIX + "404001": ERR_SCENARIO_NOT_FOUND,
    _ERROR_ID_PREFIX + "409001": ERR_DEMAND_NOT_READY,
    _ERROR_ID_PREFIX + "503001": ERR_BASE_NETWORK_MISSING,
    _ERROR_ID_PREFIX + "503002": ERR_BASE_NETWORK_CORRUPT,
    _ERROR_ID_PREFIX + "503003": ERR_DISK_LOW,
    _ERROR_ID_PREFIX + "503004": ERR_QUEUE_UNAVAILABLE,
    _ERROR_ID_PREFIX + "503005": ERR_CIRCUIT_BREAKER_OPEN,
}

# Special intervention ids -> the error they cause.
INTERVENTION_ERROR_IDS: dict[str, str] = {
    _ERROR_ID_PREFIX + "404002": ERR_INTERVENTION_NOT_FOUND,
}

# Special job ids. GET /api/jobs shows the state, GET /api/results answers with the error.
RUNNING_JOB_ID = _ERROR_ID_PREFIX + "409002"
PENDING_JOB_ID = _ERROR_ID_PREFIX + "409003"
FAILED_JOB_ID = _ERROR_ID_PREFIX + "409004"
JOB_ERROR_IDS: dict[str, str] = {
    _ERROR_ID_PREFIX + "404003": ERR_JOB_NOT_FOUND,
    RUNNING_JOB_ID: ERR_RESULT_NOT_READY,
    PENDING_JOB_ID: ERR_RESULT_NOT_READY,
    FAILED_JOB_ID: ERR_JOB_FAILED,
}

# Junctions of the pilot network, for the ISOLATED_NODES sample.
ISOLATED_NODE_IDS = ["42432847", "42432856"]

_T0 = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)
_FINISHED_AT = _T0 + timedelta(seconds=95)

# One request per intervention type, with ids of the pilot network (shown in /docs).
INTERVENTION_REQUESTS: dict[str, dict[str, Any]] = {
    "LANE_CLOSURE_OR_ADDITION": {
        "interventionType": "LANE_CLOSURE_OR_ADDITION",
        "targetElementId": "-388696206#2",
        "params": {"laneCount": 1},
    },
    "ONE_WAY_CONVERSION": {
        "interventionType": "ONE_WAY_CONVERSION",
        "targetElementId": "-375165665",
        "params": {},
    },
    "ROAD_TYPE_AND_SPEED_CHANGE": {
        "interventionType": "ROAD_TYPE_AND_SPEED_CHANGE",
        "targetElementId": "-375165665",
        "params": {"speedLimit": 30, "roadType": "highway.secondary"},
    },
    "JUNCTION_CONVERSION": {
        "interventionType": "JUNCTION_CONVERSION",
        "targetElementId": "42432847",
        "params": {"junctionType": "ROUNDABOUT"},
    },
    "SLIP_LANE_ADDITION": {
        "interventionType": "SLIP_LANE_ADDITION",
        "targetElementId": "42432847",
        "params": {"fromEdgeId": "588157336#0", "toEdgeId": "505778913#0"},
    },
    "BYPASS_ADDITION": {
        "interventionType": "BYPASS_ADDITION",
        "targetElementId": "42432847",
        "params": {"toNodeId": "6680686985", "laneCount": 1, "speedLimit": 40},
    },
}


def raise_sample_error(error_ids: dict[str, str], item_id: str, codes: tuple[str, ...]) -> None:
    """Raise the error ``item_id`` stands for, if this route can return it (``codes``)."""
    code = error_ids.get(item_id)
    if code is None or code not in codes:
        return
    raise ApiError(code, isolated_nodes=ISOLATED_NODE_IDS if code == ERR_ISOLATED_NODES else None)


# The samples are built on each call, not at import: checking the interventions
# reads config/interventions.yaml, and a caller may change its copy.


def sample_scenario(scenario_id: str = SCENARIO_ID) -> Scenario:
    """The active scenario, with two interventions in its cart."""
    return Scenario(
        scenario_id=scenario_id,
        name="Lane closure test",
        description="One lane closed on East 57th Street.",
        scenario_type=ScenarioType.INTERVENTION,
        created_at=_T0,
        interventions=[
            Intervention.model_validate(
                {"interventionId": INTERVENTION_ID}
                | INTERVENTION_REQUESTS["LANE_CLOSURE_OR_ADDITION"]
            ),
            Intervention.model_validate(
                {"interventionId": OTHER_INTERVENTION_ID}
                | INTERVENTION_REQUESTS["JUNCTION_CONVERSION"]
            ),
        ],
    )


def sample_empty_scenario(
    scenario_id: str = OTHER_SCENARIO_ID, name: str = "One-way test", description: str = ""
) -> Scenario:
    """A scenario without interventions."""
    return Scenario(
        scenario_id=scenario_id,
        name=name,
        description=description,
        scenario_type=ScenarioType.INTERVENTION,
        created_at=_T0,
    )


# --- Jobs and results -------------------------------------------------------------------


def sample_job(job_id: str = COMPLETED_JOB_ID) -> SimulationJob:
    """A job of the sample scenario. The special ids give the other states, any other id COMPLETED."""
    job = SimulationJob(
        job_id=job_id, scenario_id=SCENARIO_ID, created_at=_T0, base_network_sha256="0" * 64
    )
    if job_id == PENDING_JOB_ID:
        return job
    job = transition(job, JobStatus.RUNNING, now=_T0 + timedelta(seconds=2))
    if job_id == RUNNING_JOB_ID:
        return job
    if job_id == FAILED_JOB_ID:
        error = JobError(
            code="SIMULATION_TIMEOUT", message="The simulation took longer than 180 seconds."
        )
        return transition(job, JobStatus.FAILED, error=error, now=_T0 + timedelta(seconds=182))
    return transition(job, JobStatus.COMPLETED, now=_FINISHED_AT)


def sample_result(job_id: str = COMPLETED_JOB_ID) -> MetricResult:
    """Result of the sample scenario: every metric is filled in.

    The roads and junctions are the ones around Lexington Avenue and East 57th
    Street. The last road had no vehicles, so it has no density and no speed.
    """
    if job_id == BASELINE_JOB_ID:
        return sample_baseline()
    return MetricResult(
        job_id=job_id,
        generated_at=_FINISHED_AT,
        time_range=TimeRange(),
        total_travel_time=1_350_000,
        average_delay=46,
        density_map={
            "588157336#0": 48,
            "-587038082#1": 62,
            "497165757#0": 35,
            "-497165757#3": 30,
            "505778913#0": 25,
            "569345502#0": 40,
            "465000799#0": 45,
            "375165664#0": None,
        },
        speed_map={
            "588157336#0": 12.5,
            "-587038082#1": 8,
            "497165757#0": 16,
            "-497165757#3": 18,
            "505778913#0": 20,
            "569345502#0": 16,
            "465000799#0": 14,
            "375165664#0": None,
        },
        volume_map={
            "588157336#0": 1200,
            "-587038082#1": 992,
            "497165757#0": 1120,
            "-497165757#3": 1080,
            "505778913#0": 1000,
            "569345502#0": 1280,
            "465000799#0": 1260,
            "375165664#0": 0,
        },
        node_delay_map={"42432847": 54, "42432856": 33},
        queue_length_map={"42432847": 7.5, "42432856": 3},
        comparison=ResultComparison(
            baseline_job_id=BASELINE_JOB_ID,
            total_travel_time_change_pct=12.5,
            average_delay_change_pct=15,
        ),
        alerts=[
            Alert(
                alert_id=ALERT_ID,
                target_node_id="42432847",
                delay_ratio=1.8,
                severity=AlertSeverity.WARNING,
            )
        ],
        warnings=[
            ResultWarning(
                code="UNROUTED_DEMAND", message="12 vehicles had no route and were left out."
            )
        ],
    )


def sample_baseline(time_range: TimeRange | None = None) -> MetricResult:
    """Baseline result: no comparison, and the queue length was not calculated (null)."""
    return MetricResult(
        job_id=BASELINE_JOB_ID,
        generated_at=_T0,
        time_range=time_range or TimeRange(),
        total_travel_time=1_200_000,
        average_delay=40,
        density_map={
            "588157336#0": 40,
            "-587038082#1": 45,
            "497165757#0": 30,
            "-497165757#3": 28,
            "505778913#0": 26,
            "569345502#0": 40,
            "465000799#0": 42,
            "375165664#0": None,
        },
        speed_map={
            "588157336#0": 16,
            "-587038082#1": 12,
            "497165757#0": 19,
            "-497165757#3": 20,
            "505778913#0": 19.5,
            "569345502#0": 17,
            "465000799#0": 15,
            "375165664#0": None,
        },
        volume_map={
            "588157336#0": 1280,
            "-587038082#1": 1080,
            "497165757#0": 1140,
            "-497165757#3": 1120,
            "505778913#0": 1014,
            "569345502#0": 1360,
            "465000799#0": 1260,
            "375165664#0": 0,
        },
        node_delay_map={"42432847": 30, "42432856": 30},
    )

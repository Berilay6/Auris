"""Integration test: domain models <-> the file store.

A scenario, a job through its whole life and its result are written with
atomic_write_json at the paths DataLayout gives, read back and compared.
Also checks the base network sha256 of the committed network.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from auris.domain import (
    JOB_FILE,
    METRICS_FILE,
    SCENARIO_FILE,
    BaseNetwork,
    Intervention,
    JobStatus,
    MetricResult,
    Scenario,
    ScenarioType,
    SimulationJob,
    ensure_result_allowed,
    transition,
)
from auris.network.bootstrap import sha256_of
from auris.storage.atomic import atomic_write_json
from auris.storage.layout import DataLayout

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[3]
BASE_NET = REPO_ROOT / "auris-data" / "base_network" / "base.net.xml"
BASE_META = REPO_ROOT / "auris-data" / "base_network" / "base.net.xml.meta.json"
T0 = datetime(2026, 12, 9, 7, 0, tzinfo=UTC)


def write_and_read(path: Path, model: object) -> dict:
    atomic_write_json(path, model.to_json_dict())  # type: ignore[attr-defined]
    return json.loads(path.read_text(encoding="utf-8"))


def test_scenario_job_result_files(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    base = BaseNetwork(sha256=sha256_of(BASE_NET))

    # Scenario with one intervention -> scenarios/<id>/scenario.json
    scenario = Scenario(
        scenario_id=str(uuid.uuid4()),
        name="Lexington lane closure",
        scenario_type=ScenarioType.INTERVENTION,
        created_at=T0,
        interventions=[
            Intervention(
                intervention_id=str(uuid.uuid4()),
                intervention_type="LANE_CLOSURE_OR_ADDITION",
                target_element_id="458180187#0",
                params={"laneCount": 0},
            )
        ],
    )
    scenario_path = layout.scenario_dir(scenario.scenario_id) / SCENARIO_FILE
    assert Scenario.model_validate(write_and_read(scenario_path, scenario)) == scenario

    # Job with the audit copy -> jobs/<id>/job.json, rewritten at each state.
    job = SimulationJob(
        job_id=str(uuid.uuid4()),
        scenario_id=scenario.scenario_id,
        created_at=T0,
        interventions=scenario.interventions,
        base_network_sha256=base.sha256,
    )
    job_path = layout.job_dir(job.job_id) / JOB_FILE
    for status, seconds in [(JobStatus.RUNNING, 2), (JobStatus.COMPLETED, 150)]:
        job = transition(job, status, now=T0 + timedelta(seconds=seconds))
        stored = write_and_read(job_path, job)
        assert stored["status"] == status.value
        assert SimulationJob.model_validate(stored) == job
    assert stored["startedAt"] == "2026-12-09T07:00:02Z"
    assert stored["interventions"][0]["params"] == {"laneCount": 0}

    # Result with a "no data" edge -> results/<jobId>/metrics.json (no NaN in the file).
    result = MetricResult(
        job_id=job.job_id,
        generated_at=T0 + timedelta(seconds=151),
        time_range=job.time_range,
        total_travel_time=1000.0,
        average_delay=12.5,
        density_map={"458180187#0": None, "-388696206#2": 3.25},
    )
    ensure_result_allowed(job, result)
    metrics_path = layout.result_dir(job.job_id) / METRICS_FILE
    assert MetricResult.model_validate(write_and_read(metrics_path, result)) == result
    assert "NaN" not in metrics_path.read_text(encoding="utf-8")


# The domain sha256 type accepts the digest of the committed base network,
# and it matches the value recorded in the meta file (SCRUM-6).
def test_base_network_sha256_matches_meta() -> None:
    meta = json.loads(BASE_META.read_text(encoding="utf-8"))
    assert BaseNetwork(sha256=sha256_of(BASE_NET)).sha256 == meta["sha256"]

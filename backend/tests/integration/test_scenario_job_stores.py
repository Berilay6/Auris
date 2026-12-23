"""Integration test: ScenarioStore + CopyManager + JobStore on the committed base network (SCRUM-26).

The committed base.net.xml and manifest.json are copied into a temporary data
root. A scenario is created and opened, gets an intervention and a working
network copy, a job is queued and run to the end, and the scenario is
deleted. The base network must not change on the way (R5).
"""

from __future__ import annotations

import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from auris.domain import Intervention, JobStatus
from auris.network.bootstrap import sha256_of
from auris.network.copy_manager import MODIFIED_NETWORK_FILE, CopyManager
from auris.storage.job_store import JobStore
from auris.storage.layout import DataLayout
from auris.storage.scenario_store import ScenarioStore

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[3]
COMMITTED_BASE_DIR = REPO_ROOT / "auris-data" / "base_network"
T0 = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)


def _seed_base_network(layout: DataLayout) -> str:
    dst = layout.base_network_dir()
    dst.mkdir(parents=True, exist_ok=True)
    for fname in ("base.net.xml", "manifest.json"):
        shutil.copy2(COMMITTED_BASE_DIR / fname, dst / fname)
    return sha256_of(dst / "base.net.xml")


def test_scenario_and_job_life_cycle(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    base_sha = _seed_base_network(layout)
    copies = CopyManager(layout)
    scenarios = ScenarioStore(layout, copy_manager=copies)
    jobs = JobStore(layout)

    # The UI starts on the base map, then the user opens a saved scenario.
    scenario = scenarios.create("Lexington lane closure", now=T0)
    assert scenarios.get_active() is None
    scenarios.set_active(scenario.scenario_id)

    intervention = Intervention.model_validate(
        {
            "interventionId": str(uuid.uuid4()),
            "interventionType": "LANE_CLOSURE_OR_ADDITION",
            "targetElementId": "-388696206#2",
            "params": {"laneCount": 1},
        }
    )
    scenario = scenarios.add_intervention(scenario.scenario_id, intervention)
    assert scenarios.get_active() == scenario

    # The working copy is made from the verified base network, in the scenario folder.
    copy_path = copies.create_working_copy(scenario.scenario_id)
    assert copy_path.parent == layout.scenario_dir(scenario.scenario_id)
    assert copies.read_working_copy_meta(scenario.scenario_id).base_network_sha256 == base_sha

    # The API queues a job: it is PENDING and listed as active before the worker starts.
    job = jobs.create(scenario, base_network_sha256=base_sha, now=T0 + timedelta(seconds=1))
    assert jobs.get_running_or_pending() == [job]
    assert jobs.get(job.job_id).interventions == [intervention]

    # The worker runs it to the end.
    jobs.update_status(job.job_id, JobStatus.RUNNING, now=T0 + timedelta(seconds=2))
    done = jobs.update_status(job.job_id, JobStatus.COMPLETED, now=T0 + timedelta(seconds=60))
    assert done.status is JobStatus.COMPLETED
    assert jobs.get_running_or_pending() == []

    # Deleting the scenario removes its folder and working copy; the base map is shown again.
    scenarios.delete(scenario.scenario_id)
    assert not (layout.scenario_dir(scenario.scenario_id) / MODIFIED_NETWORK_FILE).exists()
    assert not layout.scenario_dir(scenario.scenario_id).exists()
    assert scenarios.get_active() is None

    # The job keeps its audit copy after its scenario is gone, and the base network never changed (R5).
    assert jobs.get(job.job_id) == done
    assert sha256_of(layout.base_network_dir() / "base.net.xml") == base_sha

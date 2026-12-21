"""Integration tests joining API <-> file store (SCRUM-31) and CopyManager <-> domain/SUMO net (SCRUM-32)."""

from __future__ import annotations

import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from auris.api.main import create_app
from auris.api.routes import network as network_route
from auris.domain import SCENARIO_FILE, Scenario, ScenarioType, SimulationJob
from auris.network.bootstrap import sha256_of
from auris.network.copy_manager import CopyManager
from auris.network.geojson_exporter import net_to_network_layers
from auris.orchestration.system_status import REQUIRED_DEMAND_FILES
from auris.storage.atomic import atomic_write_json
from auris.storage.layout import DataLayout

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[3]
COMMITTED_BASE_DIR = REPO_ROOT / "auris-data" / "base_network"
T0 = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)


def _seed_base_network(layout: DataLayout) -> str:
    dst = layout.base_network_dir()
    dst.mkdir(parents=True, exist_ok=True)
    for fname in ("base.net.xml", "manifest.json"):
        shutil.copy2(COMMITTED_BASE_DIR / fname, dst / fname)
    return sha256_of(dst / "base.net.xml")


def test_api_network_and_system_status_against_file_store(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    network_route.clear_network_cache()

    # 1. Cold start on empty data dir -> system/status reports missing, /api/network returns 503
    with TestClient(create_app()) as client:
        assert client.get("/api/system/status").json()["baseNetwork"] == "missing"
        assert client.get("/api/network").status_code == 503

    # 2. Seed base_network/ and demand/ -> system/status reports ok, /api/network serves 101 edges + 57 nodes
    _seed_base_network(layout)
    demand_dir = layout.demand_dir()
    demand_dir.mkdir(parents=True, exist_ok=True)
    for fname in REQUIRED_DEMAND_FILES:
        (demand_dir / fname).write_text("<demand/>\n", encoding="utf-8")

    with TestClient(create_app()) as client:
        status = client.get("/api/system/status").json()
        assert status["baseNetwork"] == "ok"
        assert status["demand"] == {"07:00-09:00": "ok"}

        net_res = client.get("/api/network")
        assert net_res.status_code == 200
        layers = net_res.json()
        assert len(layers["edges"]["features"]) == 101
        assert len(layers["nodes"]["features"]) == 57


def test_copy_manager_integrates_with_domain_and_sumolib_without_mutating_base(
    auris_data_dir: Path,
) -> None:
    layout = DataLayout(auris_data_dir)
    expected_base_sha = _seed_base_network(layout)

    scenario = Scenario(
        scenario_id=str(uuid.uuid4()),
        name="Baseline copy verification",
        scenario_type=ScenarioType.BASELINE,
        created_at=T0,
    )
    atomic_write_json(layout.scenario_dir(scenario.scenario_id) / SCENARIO_FILE, scenario.to_json_dict())

    mgr = CopyManager(layout)
    copy_path = mgr.create_working_copy(scenario.scenario_id)
    meta = mgr.read_working_copy_meta(scenario.scenario_id)

    # Working copy is a valid SUMO network readable by sumolib with identical topology
    parsed_layers = net_to_network_layers(copy_path)
    assert len(parsed_layers["edges"]["features"]) == 101
    assert len(parsed_layers["nodes"]["features"]) == 57

    # Audit digest links cleanly into SimulationJob
    job = SimulationJob(
        job_id=str(uuid.uuid4()),
        scenario_id=scenario.scenario_id,
        created_at=T0,
        interventions=scenario.interventions,
        base_network_sha256=meta.base_network_sha256,
    )
    assert job.base_network_sha256 == expected_base_sha

    # Mutate working copy and delete it -> base.net.xml digest stays invariant (R5 / TH3)
    copy_path.write_text(copy_path.read_text(encoding="utf-8").replace('speed="11.18"', 'speed="8.33"', 1), encoding="utf-8")
    assert mgr.delete_working_copy(scenario.scenario_id) is True
    assert (layout.scenario_dir(scenario.scenario_id) / SCENARIO_FILE).is_file()
    assert sha256_of(layout.base_network_dir() / "base.net.xml") == expected_base_sha

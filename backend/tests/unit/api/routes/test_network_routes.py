"""API tests for `GET /api/network` and `GET /api/system/status` (SCRUM-31)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from auris.api.main import create_app
from auris.api.routes import network as network_route
from auris.api.schemas.errors import ERR_BASE_NETWORK_CORRUPT, ERR_BASE_NETWORK_MISSING

REPO_ROOT = Path(__file__).resolve().parents[5]
COMMITTED_DATA_DIR = REPO_ROOT / "auris-data"


@pytest.fixture(autouse=True)
def _reset_cache() -> None:
    network_route.clear_network_cache()
    yield
    network_route.clear_network_cache()


def test_get_network_returns_edges_and_nodes_and_caches_in_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AURIS_DATA_DIR", str(COMMITTED_DATA_DIR))

    calls = {"count": 0}
    real_converter = network_route.net_to_network_layers

    def counted_converter(net_path: Path | str):
        calls["count"] += 1
        return real_converter(net_path)

    monkeypatch.setattr(network_route, "net_to_network_layers", counted_converter)

    app = create_app()
    with TestClient(app) as client:
        # Startup lifespan pre-warms the cache once
        assert calls["count"] == 1

        res1 = client.get("/api/network")
        assert res1.status_code == 200
        body = res1.json()

        assert set(body.keys()) == {"edges", "nodes"}
        edges = body["edges"]
        nodes = body["nodes"]

        assert edges["type"] == "FeatureCollection"
        assert len(edges["features"]) == 101
        sample_edge = edges["features"][0]["properties"]
        assert sample_edge["edgeId"]
        assert sample_edge["laneCount"] >= 1
        assert sample_edge["speedLimit"] > 0

        assert nodes["type"] == "FeatureCollection"
        assert len(nodes["features"]) == 57
        sample_node = nodes["features"][0]["properties"]
        assert sample_node["nodeId"]
        assert sample_node["junctionType"] in {"TRAFFIC_LIGHT", "PRIORITY", "ROUNDABOUT", "DEAD_END"}

        # Subsequent requests serve directly from memory without re-parsing sumolib XML
        res2 = client.get("/api/network")
        assert res2.status_code == 200
        assert res2.content == res1.content
        assert calls["count"] == 1

        status_res = client.get("/api/system/status")
        assert status_res.status_code == 200
        status_body = status_res.json()
        assert status_body["baseNetwork"] == "ok"
        assert status_body["demand"] == {"07:00-09:00": "missing"}
        assert status_body["queue"] in {"ok", "down"}
        assert status_body["breakerOpen"] is False
        assert status_body["diskLow"] is False


def test_cold_start_with_missing_base_network_does_not_crash_and_returns_503(
    auris_data_dir: Path,
) -> None:
    app = create_app()
    # Application starts cleanly even when base_network/ is completely missing
    with TestClient(app) as client:
        health_res = client.get("/api/health")
        assert health_res.status_code == 200
        assert health_res.json() == {"status": "ok"}

        status_res = client.get("/api/system/status")
        assert status_res.status_code == 200
        status_body = status_res.json()
        assert status_body["baseNetwork"] == "missing"
        assert status_body["demand"] == {"07:00-09:00": "missing"}

        net_res = client.get("/api/network")
        assert net_res.status_code == 503
        err = net_res.json()
        assert err["code"] == ERR_BASE_NETWORK_MISSING
        assert err["message"]
        assert err["suggestion"]


def test_corrupt_base_network_returns_corrupt_status_and_503(
    auris_data_dir: Path,
) -> None:
    base_dir = auris_data_dir / "base_network"
    base_dir.mkdir(parents=True)
    shutil.copy2(COMMITTED_DATA_DIR / "base_network" / "manifest.json", base_dir / "manifest.json")
    # Write altered bytes so SHA-256 no longer matches manifest.json
    (base_dir / "base.net.xml").write_bytes(b"<net><!-- tampered --></net>\n")

    app = create_app()
    with TestClient(app) as client:
        status_res = client.get("/api/system/status")
        assert status_res.status_code == 200
        assert status_res.json()["baseNetwork"] == "corrupt"

        net_res = client.get("/api/network")
        assert net_res.status_code == 503
        err = net_res.json()
        assert err["code"] == ERR_BASE_NETWORK_CORRUPT
        assert err["message"]
        assert err["suggestion"]


def test_openapi_schema_exposes_network_and_system_status_routes() -> None:
    app = create_app()
    schema = json.loads(json.dumps(app.openapi()))
    assert "/api/network" in schema["paths"]
    assert "/api/system/status" in schema["paths"]
    assert "503" in schema["paths"]["/api/network"]["get"]["responses"]

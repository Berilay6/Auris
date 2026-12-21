"""Unit tests for FastAPI app factory and cold-start lifespan in auris.api.main (SCRUM-31)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from auris.api.main import create_app
from auris.api.routes import network as network_route

REPO_ROOT = Path(__file__).resolve().parents[4]
COMMITTED_DATA_DIR = REPO_ROOT / "auris-data"


def test_lifespan_logs_degraded_warning_when_base_network_missing(
    auris_data_dir: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    network_route.clear_network_cache()
    with TestClient(create_app()) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
    captured = capsys.readouterr().out
    assert "Cold-start check degraded" in captured


def test_lifespan_prewarms_geojson_cache_when_base_network_ok(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("AURIS_DATA_DIR", str(COMMITTED_DATA_DIR))
    network_route.clear_network_cache()
    try:
        with TestClient(create_app()) as client:
            res = client.get("/api/health")
            assert res.status_code == 200
        captured = capsys.readouterr().out
        assert "Cold-start base network ready" in captured
    finally:
        network_route.clear_network_cache()

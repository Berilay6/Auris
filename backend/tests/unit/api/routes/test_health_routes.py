"""Unit tests for `/api/health` and `/api/system/status` routes in auris.api.routes.health (SCRUM-31)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from auris.api.main import create_app
from auris.api.routes import health as health_route
from auris.orchestration.system_status import SystemStatus


def test_health_and_system_status_routes_serialize_camel_case(
    auris_data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_check(_layout: object) -> SystemStatus:
        return SystemStatus(
            base_network="ok",
            demand={"07:00-09:00": "ok"},
            queue="ok",
            breaker_open=False,
            disk_low=False,
        )

    monkeypatch.setattr(health_route, "check_system_status", fake_check)

    with TestClient(create_app()) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        res = client.get("/api/system/status")
        assert res.status_code == 200
        assert res.json() == {
            "baseNetwork": "ok",
            "demand": {"07:00-09:00": "ok"},
            "queue": "ok",
            "breakerOpen": False,
            "diskLow": False,
        }

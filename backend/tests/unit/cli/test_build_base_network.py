"""Unit tests for auris.cli.build_base_network (SCRUM-6, SCRUM-30)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from auris.cli import build_base_network as cli_mod


def test_build_base_network_cli_delegates_with_data_layout(
    auris_data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def fake_build(**kwargs: Any) -> dict[str, Any]:
        captured.update(kwargs)
        return {
            "sha256": "b" * 64,
            "size_bytes": 512,
            "topology": {
                "total_edges": 2,
                "total_lanes": 4,
                "total_length_km": 0.25,
                "total_junctions": 3,
                "traffic_light_junctions": 1,
                "priority_junctions": 2,
                "dead_end_junctions": 0,
                "weakly_connected_components": 1,
                "strongly_connected_component_sizes": [3],
                "main_scc_ratio": 1.0,
                "avenue_directions": {},
                "warnings": [],
            },
        }

    monkeypatch.setattr(cli_mod, "build_base_network", fake_build)

    rc = cli_mod.main(["--force"])
    assert rc == 0
    assert captured["out_path"] == (auris_data_dir / "base_network" / "base.net.xml").resolve()
    assert captured["force"] is True


def test_build_base_network_cli_returns_1_when_output_exists_without_force(
    auris_data_dir: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    base_dir = auris_data_dir / "base_network"
    base_dir.mkdir(parents=True)
    (base_dir / "midtown_east.osm").write_bytes(b"<osm/>\n")
    (base_dir / "base.net.xml").write_bytes(b"<net/>\n")

    with caplog.at_level(logging.ERROR):
        rc = cli_mod.main([])

    assert rc == 1
    assert "--force" in caplog.text

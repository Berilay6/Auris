"""Unit tests for auris.cli.bootstrap_network (SCRUM-30)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from auris.cli import bootstrap_network as cli_mod
from auris.network.bootstrap import ConfigError
from auris.sumo.cli import SumoCommandError


def _sample_manifest() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "base_network": {
            "file": "base.net.xml",
            "sha256": "a" * 64,
            "size_bytes": 1024,
            "total_edges": 2,
            "total_junctions": 3,
            "traffic_light_junctions": 1,
        },
    }


def test_cli_uses_data_layout_from_env_and_forwards_flags(
    auris_data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def fake_bootstrap(**kwargs: Any) -> dict[str, Any]:
        captured.update(kwargs)
        return _sample_manifest()

    monkeypatch.setattr(cli_mod, "bootstrap_network", fake_bootstrap)

    rc = cli_mod.main(["--force", "--no-cache", "--no-typemap"])
    assert rc == 0
    assert captured["layout"].root == auris_data_dir.resolve()
    assert captured["force"] is True
    assert captured["use_cache"] is False
    assert captured["typemap_path"] is None


def test_cli_accepts_explicit_output_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    custom_root = tmp_path / "custom-data"
    captured: dict[str, Any] = {}

    def fake_bootstrap(**kwargs: Any) -> dict[str, Any]:
        captured.update(kwargs)
        return _sample_manifest()

    monkeypatch.setattr(cli_mod, "bootstrap_network", fake_bootstrap)

    rc = cli_mod.main(["--output-dir", str(custom_root)])
    assert rc == 0
    assert captured["layout"].root == custom_root.resolve()


def test_cli_returns_1_and_logs_message_when_outputs_exist_without_force(
    auris_data_dir: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    base_dir = auris_data_dir / "base_network"
    base_dir.mkdir(parents=True)
    existing = base_dir / "base.net.xml"
    existing.write_bytes(b"<net/>\n")
    before_mtime = existing.stat().st_mtime_ns

    with caplog.at_level(logging.ERROR):
        rc = cli_mod.main([])

    assert rc == 1
    assert "--force" in caplog.text
    assert existing.read_bytes() == b"<net/>\n"
    assert existing.stat().st_mtime_ns == before_mtime


def test_cli_returns_2_on_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken_bootstrap(**_kwargs: Any) -> dict[str, Any]:
        raise ConfigError("invalid region.boundary")

    monkeypatch.setattr(cli_mod, "bootstrap_network", broken_bootstrap)
    assert cli_mod.main([]) == 2


def test_cli_returns_3_on_sumo_or_download_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_sumo(**_kwargs: Any) -> dict[str, Any]:
        raise SumoCommandError(["netconvert"], 1, "netconvert failed")

    monkeypatch.setattr(cli_mod, "bootstrap_network", failing_sumo)
    assert cli_mod.main([]) == 3

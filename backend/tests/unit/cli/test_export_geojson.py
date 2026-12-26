"""Unit tests for auris.cli.export_geojson (SCRUM-19, SCRUM-33)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from auris.cli import export_geojson as cli_mod

REPO_ROOT = Path(__file__).resolve().parents[4]
BASE_NET_XML = REPO_ROOT / "auris-data" / "base_network" / "base.net.xml"


def test_output_is_required(capsys: pytest.CaptureFixture[str]) -> None:
    # The frontend loads GET /api/network; the CLI must never write into the repo by default.
    with pytest.raises(SystemExit) as exc_info:
        cli_mod.parse_args(["--input", str(BASE_NET_XML)])

    assert exc_info.value.code == 2
    assert "--output" in capsys.readouterr().err


def test_no_default_output_inside_frontend() -> None:
    assert not hasattr(cli_mod, "DEFAULT_OUTPUT")


def test_writes_the_edges_to_the_given_path(tmp_path: Path) -> None:
    assert BASE_NET_XML.is_file(), f"Missing base network fixture: {BASE_NET_XML}"
    output = tmp_path / "network.geojson"

    exit_code = cli_mod.main(["--input", str(BASE_NET_XML), "--output", str(output)])

    assert exit_code == 0
    geojson = json.loads(output.read_text(encoding="utf-8"))
    assert geojson["type"] == "FeatureCollection"
    assert len(geojson["features"]) == 101  # All non-internal edges of base.net.xml


def test_missing_input_returns_exit_code_2(tmp_path: Path) -> None:
    output = tmp_path / "network.geojson"

    exit_code = cli_mod.main(
        ["--input", str(tmp_path / "does_not_exist.net.xml"), "--output", str(output)]
    )

    assert exit_code == 2
    assert not output.exists()

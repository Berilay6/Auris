"""End-to-end integration tests for the bootstrap pipeline with real SUMO netconvert (SCRUM-30).

Tests remain completely offline (`auris-tests` runs with `network_mode: none`): the OSMnx Overpass
download step is stubbed with `tests/fixtures/minimal_pilot.osm`, while SUMO 1.28.0 `netconvert`
runs for real against `config/pilot_region.yaml`, `config/sumo/netconvert.netccfg`, and
`config/sumo/osm-speeds.typ.xml`.
"""

from __future__ import annotations

import json
import logging
import sys
import types
from pathlib import Path

import pytest

from auris.cli import bootstrap_network as cli_mod
from auris.network import bootstrap
from auris.network.bootstrap import sha256_of

FIXTURE_OSM = Path(__file__).resolve().parents[1] / "fixtures" / "minimal_pilot.osm"


def _install_offline_osmnx_stub(monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide an offline `osmnx` stub that writes `minimal_pilot.osm` with shuffled runtime timestamps."""
    raw_fixture = FIXTURE_OSM.read_text(encoding="utf-8")

    fake_ox = types.ModuleType("osmnx")
    fake_ox.settings = types.SimpleNamespace(
        all_oneway=False,
        useful_tags_way=["highway", "lanes", "maxspeed", "name", "oneway"],
        useful_tags_node=["highway"],
        overpass_settings="",
        use_cache=True,
        cache_folder="",
        log_console=False,
    )

    counter = {"calls": 0}

    def fake_save_graph_xml(_graph: object, filepath: Path) -> None:
        counter["calls"] += 1
        # Inject a distinct runtime timestamp and CRLF on every call to prove normalization determinism
        varied = raw_fixture.replace(
            "2026-10-01T00:00:00Z",
            f"2026-12-14T09:00:0{counter['calls']}Z",
        ).replace("\n", "\r\n")
        Path(filepath).write_bytes(varied.encode("utf-8"))

    fake_ox.io = types.SimpleNamespace(save_graph_xml=fake_save_graph_xml)
    monkeypatch.setitem(sys.modules, "osmnx", fake_ox)

    class FakeGraph:
        def number_of_nodes(self) -> int:
            return 4

        def number_of_edges(self) -> int:
            return 2

    monkeypatch.setattr(bootstrap, "download_graph", lambda _cfg: FakeGraph())
    monkeypatch.setattr(bootstrap, "_detect_osmnx_version", lambda: "2.1.1")


@pytest.mark.integration
def test_bootstrap_cli_empty_data_dir_and_force_guard(
    auris_data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _install_offline_osmnx_stub(monkeypatch)

    # 1. Empty auris-data -> single command creates .osm, base.net.xml, and manifest.json
    assert cli_mod.main([]) == 0

    base_dir = auris_data_dir / "base_network"
    osm_path = base_dir / "midtown_east.osm"
    net_path = base_dir / "base.net.xml"
    manifest_path = base_dir / "manifest.json"

    assert sorted(p.name for p in base_dir.iterdir()) == [
        "base.net.xml",
        "base.net.xml.meta.json",
        "manifest.json",
        "midtown_east.osm",
        "midtown_east.osm.meta.json",
    ]

    for f in base_dir.iterdir():
        assert not f.name.startswith(".") and not f.name.endswith(".tmp")
        assert b"\r" not in f.read_bytes(), f"{f.name} must use LF line endings"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["base_network"]["sha256"] == sha256_of(net_path)
    assert manifest["source"]["osm_sha256"] == sha256_of(osm_path)
    assert manifest["base_network"]["total_edges"] >= 1
    assert "1.28.0" in manifest["versions"]["sumo_netconvert"]
    assert manifest["versions"]["osmnx"] == "2.1.1"
    assert "ODbL" in manifest["source"]["attribution"]

    # Untagged Lexington Avenue way in minimal_pilot.osm must get 11.18 m/s (25 mph) from osm-speeds.typ.xml
    net_text = net_path.read_text(encoding="utf-8")
    assert 'speed="11.18"' in net_text
    assert 'speed="27.78"' not in net_text

    # 2. Second run without --force -> touches no files and logs a clear message
    snapshots_before = {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in base_dir.iterdir()}

    caplog.clear()
    with caplog.at_level(logging.ERROR):
        rc_second = cli_mod.main([])

    assert rc_second == 1
    assert "--force" in caplog.text
    for f in base_dir.iterdir():
        before_bytes, before_mtime = snapshots_before[f.name]
        assert f.read_bytes() == before_bytes
        assert f.stat().st_mtime_ns == before_mtime


@pytest.mark.integration
def test_bootstrap_reproducibility_across_two_independent_runs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Same inputs produce byte-identical .osm and base.net.xml across two installs (TH3)."""
    _install_offline_osmnx_stub(monkeypatch)

    dir_a = tmp_path / "install_a"
    dir_b = tmp_path / "install_b"

    assert cli_mod.main(["--output-dir", str(dir_a)]) == 0
    assert cli_mod.main(["--output-dir", str(dir_b)]) == 0

    osm_a = dir_a / "base_network" / "midtown_east.osm"
    osm_b = dir_b / "base_network" / "midtown_east.osm"
    net_a = dir_a / "base_network" / "base.net.xml"
    net_b = dir_b / "base_network" / "base.net.xml"
    man_a = json.loads((dir_a / "base_network" / "manifest.json").read_text(encoding="utf-8"))
    man_b = json.loads((dir_b / "base_network" / "manifest.json").read_text(encoding="utf-8"))

    assert osm_a.read_bytes() == osm_b.read_bytes()
    assert net_a.read_bytes() == net_b.read_bytes()
    assert man_a["base_network"]["sha256"] == man_b["base_network"]["sha256"] == sha256_of(net_a)

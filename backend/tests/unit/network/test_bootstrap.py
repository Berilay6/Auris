"""Unit tests for immutable base network bootstrap, manifest, and checksum helpers (SCRUM-6, SCRUM-30)."""

from __future__ import annotations

import json
import subprocess
import sys
import types
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from auris.network import bootstrap
from auris.network.bootstrap import (
    ConfigError,
    bootstrap_network,
    load_netconvert_boundary,
    load_region_config,
    normalize_net_xml_header,
    normalize_osm_xml_bytes,
    sha256_of,
    sha256_of_text,
)
from auris.storage.layout import DataLayout

REPO_ROOT = Path(__file__).resolve().parents[4]
PILOT_CONFIG = REPO_ROOT / "config" / "pilot_region.yaml"
NETCCFG = REPO_ROOT / "config" / "sumo" / "netconvert.netccfg"
TYPEMAP = REPO_ROOT / "config" / "sumo" / "osm-speeds.typ.xml"

BASE_NET_DIR = DataLayout(REPO_ROOT / "auris-data").base_network_dir()
MIDTOWN_OSM = BASE_NET_DIR / "midtown_east.osm"
BASE_NET_XML = BASE_NET_DIR / "base.net.xml"
BASE_NET_META = BASE_NET_DIR / "base.net.xml.meta.json"
MANIFEST_JSON = BASE_NET_DIR / "manifest.json"


# --------------------------------------------------------------------------- checksums & XML normalization


def test_sha256_of_text_is_identical_for_crlf_and_lf(tmp_path: Path) -> None:
    lf_file = tmp_path / "sample_lf.xml"
    crlf_file = tmp_path / "sample_crlf.xml"

    lf_bytes = b"<net>\n  <edge id='e1'/>\n</net>\n"
    crlf_bytes = b"<net>\r\n  <edge id='e1'/>\r\n</net>\r\n"

    lf_file.write_bytes(lf_bytes)
    crlf_file.write_bytes(crlf_bytes)

    assert sha256_of(lf_file) != sha256_of(crlf_file)
    assert sha256_of_text(lf_file) == sha256_of_text(crlf_file)


def test_normalize_net_xml_header_strips_carriage_returns_and_paths() -> None:
    raw = (
        '<?xml version="1.0" encoding="UTF-8"?>\r\n'
        "<!-- generated on 2026-11-25 10:00:00 by Eclipse SUMO netconvert 1.28.0\r\n"
        '    <osm-files value="C:\\abs\\midtown_east.osm"/>\r\n'
        '    <output-file value="/tmp/xyz/base.net.xml"/>\r\n'
        '    <type-files value="C:\\sumo\\osmNetconvert.typ.xml,C:\\cfg\\osm-speeds.typ.xml"/>\r\n'
        "-->\r\n"
        "<net/>\r\n"
    )
    out = normalize_net_xml_header(
        raw,
        snapshot_date="2026-10-01T00:00:00Z",
        osm_name="midtown_east.osm",
        out_name="base.net.xml",
        type_names="osmNetconvert.typ.xml,osm-speeds.typ.xml",
    )
    assert "\r" not in out
    assert "2026-10-01T00:00:00Z" in out
    assert 'value="midtown_east.osm"' in out
    assert 'value="base.net.xml"' in out
    assert 'value="osmNetconvert.typ.xml,osm-speeds.typ.xml"' in out


def test_normalize_osm_xml_bytes_sorts_tags_and_stamps_date_deterministically() -> None:
    xml_a = (
        b"<?xml version='1.0' encoding='utf-8'?>\r\n"
        b'<osm version="0.6" generator="OSMnx 2.1.1">\r\n'
        b'  <way timestamp="2026-12-01T10:00:00Z" id="10">\r\n'
        b'    <nd ref="1"/>\r\n'
        b'    <tag k="oneway" v="yes"/>\r\n'
        b'    <tag k="highway" v="primary"/>\r\n'
        b"  </way>\r\n"
        b"</osm>\r\n"
    )
    xml_b = (
        b"<?xml version='1.0' encoding='utf-8'?>\n"
        b'<osm generator="OSMnx 2.1.1" version="0.6">\n'
        b'  <way id="10" timestamp="2026-12-02T22:30:00Z">\n'
        b'    <tag k="highway" v="primary"/>\n'
        b'    <nd ref="1"/>\n'
        b'    <tag k="oneway" v="yes"/>\n'
        b"  </way>\n"
        b"</osm>\n"
    )
    norm_a = normalize_osm_xml_bytes(xml_a, "2026-10-01T00:00:00Z")
    norm_b = normalize_osm_xml_bytes(xml_b, "2026-10-01T00:00:00Z")
    assert norm_a == norm_b
    assert b"\r" not in norm_a
    assert b'timestamp="2026-10-01T00:00:00Z"' in norm_a


def test_normalize_osm_xml_bytes_matches_committed_osm_with_lf_endings() -> None:
    raw = MIDTOWN_OSM.read_bytes()
    normalized = normalize_osm_xml_bytes(raw, "2026-10-01T00:00:00Z")
    assert b"\r" not in normalized
    assert normalized == raw.replace(b"\r\n", b"\n")


# --------------------------------------------------------------------------- region config


def test_load_netconvert_boundary_reads_unbuffered_polygon() -> None:
    boundary = load_netconvert_boundary(PILOT_CONFIG)
    coords = [float(v) for v in boundary.split(",")]
    # 5 [lon, lat] pairs (closed 4-corner ring) = 10 floats
    assert len(coords) == 10
    assert (coords[0], coords[1]) == (coords[-2], coords[-1])


def test_missing_pilot_config_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_netconvert_boundary(tmp_path / "missing.yaml")
    with pytest.raises(FileNotFoundError):
        load_region_config(tmp_path / "missing.yaml")


def test_load_region_config_reads_pilot_region() -> None:
    cfg = load_region_config(PILOT_CONFIG)
    assert cfg.region_id == "midtown_east"
    assert cfg.boundary_type == "polygon"
    assert cfg.polygon is not None and len(cfg.polygon) == 5
    assert cfg.buffer_m == 20.0
    assert cfg.snapshot_date == "2026-10-01T00:00:00Z"
    assert cfg.output_dir == "base_network"
    assert cfg.output_filename == "midtown_east.osm"


@pytest.mark.parametrize(
    ("yaml_text", "match"),
    [
        (
            """
region:
  id: test_region
  boundary:
    type: polygon
    polygon: [[-73.97, 40.76], [-73.96, 40.76], [-73.96, 40.75], [-73.97, 40.75]]
osm:
  network_type: drive
  snapshot_date: "2026-10-01T00:00:00Z"
output:
  dir: base_network
""",
            "not closed",
        ),
        (
            """
region:
  id: test_region
  boundary:
    type: bbox
    bbox: {west: -73.95, south: 40.75, east: -73.97, north: 40.76}
osm:
  network_type: drive
  snapshot_date: "2026-10-01T00:00:00Z"
output:
  dir: base_network
""",
            "west < east",
        ),
        (
            """
region:
  id: test_region
  boundary:
    type: bbox
    bbox: {west: -200.0, south: 40.75, east: -73.96, north: 40.76}
osm:
  network_type: drive
  snapshot_date: "2026-10-01T00:00:00Z"
output:
  dir: base_network
""",
            "invalid coordinate",
        ),
        (
            """
region:
  id: test_region
  boundary:
    type: bbox
    bbox: {west: -73.97, south: 40.75, east: -73.96, north: 40.76}
    buffer_m: -5
osm:
  network_type: drive
  snapshot_date: "2026-10-01T00:00:00Z"
output:
  dir: base_network
""",
            "buffer_m",
        ),
        (
            """
region:
  id: test_region
  boundary:
    type: bbox
    bbox: {west: -73.97, south: 40.75, east: -73.96, north: 40.76}
osm:
  network_type: drive
  snapshot_date: "2026/10/01"
output:
  dir: base_network
""",
            "snapshot_date",
        ),
        (
            """
region:
  id: test_region
  boundary:
    type: bbox
    bbox: {west: -73.97, south: 40.75, east: -73.96, north: 40.76}
osm:
  network_type: drive
  snapshot_date: "2026-10-01T00:00:00Z"
output:
  dir: other_folder
""",
            "output.dir",
        ),
        (
            """
region:
  id: test_region
  boundary:
    type: bbox
    bbox: {west: -73.97, south: 40.75, east: -73.96, north: 40.76}
osm:
  network_type: drive
  snapshot_date: "2026-10-01T00:00:00Z"
output:
  dir: base_network
  filename: ../escape.osm
""",
            "output.filename",
        ),
    ],
)
def test_load_region_config_rejects_invalid_configs(tmp_path: Path, yaml_text: str, match: str) -> None:
    cfg_path = tmp_path / "bad.yaml"
    cfg_path.write_text(yaml_text, encoding="utf-8")
    with pytest.raises(ConfigError, match=match):
        load_region_config(cfg_path)


# --------------------------------------------------------------------------- committed base network & manifest


def test_generated_base_network_uses_lf_and_matches_meta() -> None:
    assert BASE_NET_XML.is_file(), f"Missing {BASE_NET_XML}"
    assert BASE_NET_META.is_file(), f"Missing {BASE_NET_META}"

    raw_bytes = BASE_NET_XML.read_bytes()
    assert b"\r" not in raw_bytes, "base.net.xml must use LF line endings only"

    meta_bytes = BASE_NET_META.read_bytes()
    assert b"\r" not in meta_bytes, "base.net.xml.meta.json must use LF line endings only"

    meta = json.loads(meta_bytes.decode("utf-8"))
    assert sha256_of(BASE_NET_XML) == meta["sha256"]
    assert meta["typemap_file"] == "osm-speeds.typ.xml"
    assert meta["typemap_sha256"]


def test_committed_manifest_matches_base_network_and_uses_lf() -> None:
    assert MANIFEST_JSON.is_file(), f"Missing {MANIFEST_JSON}"

    raw_bytes = MANIFEST_JSON.read_bytes()
    assert b"\r" not in raw_bytes, "manifest.json must use LF line endings only"

    manifest = json.loads(raw_bytes.decode("utf-8"))
    assert manifest["schema_version"] == 1
    assert manifest["region"]["id"] == "midtown_east"
    assert manifest["region"]["boundary"]["type"] == "polygon"
    assert len(manifest["region"]["boundary"]["polygon"]) == 5

    assert "ODbL" in manifest["source"]["attribution"]
    assert manifest["source"]["osm_snapshot_date"] == "2026-10-01T00:00:00Z"
    assert manifest["source"]["downloaded_at"]
    assert manifest["source"]["osm_file"] == "midtown_east.osm"
    assert manifest["source"]["osm_sha256"] == sha256_of(MIDTOWN_OSM)

    assert manifest["base_network"]["file"] == "base.net.xml"
    assert manifest["base_network"]["sha256"] == sha256_of(BASE_NET_XML)
    assert manifest["base_network"]["total_edges"] == 101

    assert manifest["versions"]["osmnx"]
    assert "1.28.0" in manifest["versions"]["sumo_netconvert"]


def test_third_party_notices_includes_openstreetmap_odbl_attribution() -> None:
    assert "OpenStreetMap" in bootstrap.OSM_ATTRIBUTION
    assert "ODbL 1.0" in bootstrap.OSM_ATTRIBUTION
    assert "https://www.openstreetmap.org/copyright" in bootstrap.OSM_ATTRIBUTION

    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    assert manifest["source"]["attribution"] == bootstrap.OSM_ATTRIBUTION

    notices_path = REPO_ROOT / "THIRD_PARTY_NOTICES.md"
    if notices_path.is_file():
        content = notices_path.read_text(encoding="utf-8")
        assert "OpenStreetMap" in content
        assert "ODbL" in content
        assert "https://www.openstreetmap.org/copyright" in content


def test_base_network_speeds_and_primary_link_restored() -> None:
    text = BASE_NET_XML.read_text(encoding="utf-8")
    # A1: No lane or type should carry SUMO's 27.78 m/s (100 km/h) fallback speed
    assert 'speed="27.78"' not in text

    # A7: OSM way 993383311 (primary_link near 3rd Ave & E 58th St) must be present
    root = ET.fromstring(text)
    normal_edge_ids = [
        e.get("id", "") for e in root.findall("edge") if e.get("function") != "internal"
    ]
    assert any("993383311" in eid for eid in normal_edge_ids), (
        "Expected primary_link way 993383311 to be retained in base.net.xml"
    )


# --------------------------------------------------------------------------- bootstrap_network guard & unit flow


@pytest.mark.parametrize("existing_name", ["midtown_east.osm", "base.net.xml", "manifest.json"])
def test_bootstrap_network_refuses_overwrite_without_force_and_leaves_files_untouched(
    auris_data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    existing_name: str,
) -> None:
    layout = DataLayout(auris_data_dir)
    base_dir = layout.base_network_dir()
    base_dir.mkdir(parents=True, exist_ok=True)

    sentinel = b"immutable-existing-content\n"
    target = base_dir / existing_name
    target.write_bytes(sentinel)
    before_mtime = target.stat().st_mtime_ns

    def forbidden_download(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("download_graph must not be called when outputs already exist without --force")

    monkeypatch.setattr(bootstrap, "download_graph", forbidden_download)

    with pytest.raises(FileExistsError, match="--force"):
        bootstrap_network(
            layout=layout,
            pilot_config_path=PILOT_CONFIG,
            netccfg_path=NETCCFG,
            typemap_path=TYPEMAP,
            force=False,
        )

    assert target.read_bytes() == sentinel
    assert target.stat().st_mtime_ns == before_mtime
    assert sorted(p.name for p in base_dir.iterdir()) == [existing_name]


def test_bootstrap_network_unit_orchestration_writes_all_outputs_atomically(
    auris_data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Offline unit check of bootstrap_network without requiring osmnx or real netconvert."""
    fake_ox = types.ModuleType("osmnx")
    fake_ox.settings = types.SimpleNamespace(
        all_oneway=False,
        useful_tags_way=["highway", "name"],
        useful_tags_node=["highway"],
        overpass_settings="",
        use_cache=True,
        cache_folder="",
        log_console=False,
    )

    def fake_save_graph_xml(_graph: object, filepath: Path) -> None:
        Path(filepath).write_bytes(
            b"<?xml version='1.0' encoding='utf-8'?>\r\n"
            b'<osm version="0.6" generator="OSMnx 2.1.1">\r\n'
            b'  <node id="1" lat="40.760" lon="-73.970" timestamp="2026-12-04T00:00:00Z"/>\r\n'
            b'  <node id="2" lat="40.761" lon="-73.969" timestamp="2026-12-04T00:00:00Z"/>\r\n'
            b'  <way id="10" timestamp="2026-12-04T00:00:00Z">\r\n'
            b'    <nd ref="1"/><nd ref="2"/>\r\n'
            b'    <tag k="name" v="Park Avenue"/>\r\n'
            b'    <tag k="highway" v="primary"/>\r\n'
            b"  </way>\r\n"
            b"</osm>\r\n"
        )

    fake_ox.io = types.SimpleNamespace(save_graph_xml=fake_save_graph_xml)
    monkeypatch.setitem(sys.modules, "osmnx", fake_ox)

    class FakeGraph:
        def number_of_nodes(self) -> int:
            return 2

        def number_of_edges(self) -> int:
            return 1

    monkeypatch.setattr(bootstrap, "download_graph", lambda _cfg: FakeGraph())
    monkeypatch.setattr(bootstrap, "_detect_osmnx_version", lambda: "2.1.1")
    monkeypatch.setattr(bootstrap, "find_sumo_binary", lambda _name: Path("/fake/netconvert"))
    monkeypatch.setattr(bootstrap, "get_binary_version", lambda _bin: "Eclipse SUMO netconvert 1.28.0")
    monkeypatch.setattr(
        bootstrap,
        "_prepare_netconvert_typemap",
        lambda _tp: (["--type-files", "osmNetconvert.typ.xml,osm-speeds.typ.xml"], "osmNetconvert.typ.xml,osm-speeds.typ.xml"),
    )

    def fake_run_netconvert(
        _netccfg: Path,
        *,
        osm_file: Path | None = None,
        output_file: Path | None = None,
        extra_args: list[str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        assert osm_file is not None and osm_file.is_file()
        assert output_file is not None
        assert extra_args is not None and "--keep-edges.in-geo-boundary" in extra_args
        output_file.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\r\n'
            "<!-- generated on 2026-12-04 12:00:00 by Eclipse SUMO netconvert 1.28.0\r\n"
            f'    <osm-files value="{osm_file}"/>\r\n'
            f'    <output-file value="{output_file}"/>\r\n'
            '    <type-files value="/sumo/osmNetconvert.typ.xml,/cfg/osm-speeds.typ.xml"/>\r\n'
            "-->\r\n"
            "<net>\r\n"
            '  <location netOffset="0,0" convBoundary="0,0,10,10" origBoundary="-73.97,40.75,-73.96,40.76" projParameter="+proj=utm"/>\r\n'
            '  <junction id="1" type="traffic_light" x="0" y="0" incLanes="" intLanes="" shape="0,0"/>\r\n'
            '  <junction id="2" type="priority" x="0" y="100" incLanes="10_0" intLanes="" shape="0,100"/>\r\n'
            '  <edge id="10" from="1" to="2" name="Park Avenue" type="highway.primary">\r\n'
            '    <lane id="10_0" index="0" speed="11.18" length="100.0" shape="0,0 0,100"/>\r\n'
            "  </edge>\r\n"
            "</net>\r\n",
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(args=["netconvert"], returncode=0, stdout="", stderr="")

    monkeypatch.setattr(bootstrap, "run_netconvert", fake_run_netconvert)

    layout = DataLayout(auris_data_dir)
    manifest = bootstrap_network(
        layout=layout,
        pilot_config_path=PILOT_CONFIG,
        netccfg_path=NETCCFG,
        typemap_path=TYPEMAP,
        force=False,
    )

    base_dir = layout.base_network_dir()
    files = sorted(p.name for p in base_dir.iterdir())
    assert files == [
        "base.net.xml",
        "base.net.xml.meta.json",
        "manifest.json",
        "midtown_east.osm",
        "midtown_east.osm.meta.json",
    ]
    for f in base_dir.iterdir():
        assert b"\r" not in f.read_bytes(), f"{f.name} must use LF line endings"

    assert manifest["base_network"]["sha256"] == sha256_of(base_dir / "base.net.xml")
    assert manifest["source"]["osm_sha256"] == sha256_of(base_dir / "midtown_east.osm")
    assert manifest["base_network"]["total_edges"] == 1
    assert manifest["versions"]["osmnx"] == "2.1.1"
    assert manifest["versions"]["sumo_netconvert"] == "Eclipse SUMO netconvert 1.28.0"

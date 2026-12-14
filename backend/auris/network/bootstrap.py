"""Immutable base network bootstrap pipeline (SCRUM-5, SCRUM-6, SCRUM-30; HLD MK2, §3.2.4, §3.4.4).

Unifies the two-step initial setup flow for a pilot region:
  1. Download the drive road network from OpenStreetMap at a pinned snapshot date via OSMnx
     and write a deterministic, LF-normalized `<region_id>.osm` + `.meta.json`.
  2. Convert `<region_id>.osm` into `base.net.xml` via SUMO `netconvert` (through `auris.sumo.cli`),
     normalize runtime headers and line endings to LF, inspect topology, and write both
     `base.net.xml.meta.json` and `manifest.json` atomically via `auris.storage.atomic`.

All outputs under `base_network/` are read-only during normal operation (MK2) and cannot be
overwritten unless `--force` (`force=True`) is explicitly supplied (HLD §3.5.2).
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as pkg_version
from pathlib import Path
from typing import Any

import yaml

from auris.storage.atomic import atomic_write_bytes, atomic_write_json, atomic_write_text
from auris.storage.layout import DataLayout
from auris.sumo.cli import find_sumo_binary, find_sumo_home, get_binary_version, run_netconvert

log = logging.getLogger("auris.network.bootstrap")

# backend/auris/network/bootstrap.py -> parents[3] is the repo root
REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PILOT_CONFIG = REPO_ROOT / "config" / "pilot_region.yaml"
DEFAULT_NETCCFG = REPO_ROOT / "config" / "sumo" / "netconvert.netccfg"
DEFAULT_TYPEMAP = REPO_ROOT / "config" / "sumo" / "osm-speeds.typ.xml"

BASE_NET_FILENAME = "base.net.xml"
MANIFEST_FILENAME = "manifest.json"
OSM_PROVIDER = "OpenStreetMap (Overpass API)"
OSM_ATTRIBUTION = "© OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright)"

# Matches SUMO's runtime timestamp comment:
#   <!-- generated on 2026-11-19 15:40:00 by Eclipse SUMO netconvert 1.28.0
_GENERATED_ON_RE = re.compile(r"(<!-- generated on )([^b]+?)( by Eclipse SUMO)")
# Matches machine-specific file paths that SUMO embeds inside the header comment
_OSM_ATTR_RE = re.compile(r'(<osm-files value=")([^"]+)("/>)')
_OUT_ATTR_RE = re.compile(r'(<output-file value=")([^"]+)("/>)')
_TYPE_ATTR_RE = re.compile(r'(<type-files value=")([^"]+)("/>)')


class ConfigError(ValueError):
    """Raised when `pilot_region.yaml` has missing or invalid fields."""


@dataclass(frozen=True)
class RegionConfig:
    region_id: str
    name: str
    boundary_type: str  # "polygon" | "bbox"
    polygon: list[tuple[float, float]] | None
    bbox: tuple[float, float, float, float] | None  # (west, south, east, north)
    buffer_m: float
    network_type: str
    snapshot_date: str
    truncate_by_edge: bool
    extra_way_tags: list[str]
    extra_node_tags: list[str]
    output_dir: str
    output_filename: str


# --------------------------------------------------------------------------- checksums


def sha256_of(path: Path) -> str:
    """Raw byte-level SHA-256 (used for binary-preserved `.osm` and `base.net.xml` files)."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_of_text(path: Path) -> str:
    """SHA-256 of a text file with CRLF normalized to LF (same on every OS)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


# --------------------------------------------------------------------------- region config


def _require(mapping: dict[str, Any], key: str, where: str) -> Any:
    if not isinstance(mapping, dict) or key not in mapping or mapping[key] is None:
        prefix = f"{where}." if where else ""
        raise ConfigError(f"missing field '{prefix}{key}'")
    return mapping[key]


def _check_lon_lat(lon: float, lat: float, where: str) -> None:
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ConfigError(
            f"{where}: invalid coordinate [lon={lon}, lat={lat}] (order must be [longitude, latitude])"
        )


def load_region_config(path: Path) -> RegionConfig:
    """Load and validate `config/pilot_region.yaml`."""
    if not path.is_file():
        raise FileNotFoundError(f"Pilot region config not found: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: root must be a YAML mapping")

    region = _require(raw, "region", "")
    boundary = _require(region, "boundary", "region")
    osm = _require(raw, "osm", "")
    output = _require(raw, "output", "")

    btype = _require(boundary, "type", "region.boundary")
    polygon: list[tuple[float, float]] | None = None
    bbox: tuple[float, float, float, float] | None = None
    if btype == "polygon":
        pts = _require(boundary, "polygon", "region.boundary")
        if not isinstance(pts, list) or len(pts) < 4:
            raise ConfigError("region.boundary.polygon must be a closed ring of at least 4 points")
        polygon = []
        for i, p in enumerate(pts):
            if not (isinstance(p, list) and len(p) == 2):
                raise ConfigError(f"region.boundary.polygon[{i}] must be of the form [lon, lat]")
            lon, lat = float(p[0]), float(p[1])
            _check_lon_lat(lon, lat, f"region.boundary.polygon[{i}]")
            polygon.append((lon, lat))
        if polygon[0] != polygon[-1]:
            raise ConfigError("region.boundary.polygon is not closed: first and last points must be equal")
    elif btype == "bbox":
        b = _require(boundary, "bbox", "region.boundary")
        west, south, east, north = (
            float(_require(b, k, "region.boundary.bbox")) for k in ("west", "south", "east", "north")
        )
        _check_lon_lat(west, south, "region.boundary.bbox")
        _check_lon_lat(east, north, "region.boundary.bbox")
        if not (west < east and south < north):
            raise ConfigError("region.boundary.bbox: requires west < east and south < north")
        bbox = (west, south, east, north)
    else:
        raise ConfigError(f"region.boundary.type must be 'polygon' or 'bbox', got '{btype}'")

    buffer_m = float(boundary.get("buffer_m") or 0)
    if buffer_m < 0:
        raise ConfigError("region.boundary.buffer_m must not be negative")

    snapshot = str(_require(osm, "snapshot_date", "osm"))
    try:
        datetime.strptime(snapshot, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ConfigError(
            f"osm.snapshot_date must be formatted as 'YYYY-MM-DDTHH:MM:SSZ': {snapshot!r}"
        ) from exc

    region_id = str(_require(region, "id", "region"))
    if not region_id.replace("_", "").replace("-", "").isalnum():
        raise ConfigError(f"region.id may only contain letters, digits, '_' and '-': {region_id!r}")

    output_dir = str(_require(output, "dir", "output"))
    if output_dir != "base_network":
        raise ConfigError(f"output.dir must be 'base_network' (HLD §3.4.4), got {output_dir!r}")

    output_filename = str(output.get("filename") or f"{region_id}.osm")
    if Path(output_filename).name != output_filename or output_filename in {".", ".."}:
        raise ConfigError(f"output.filename must be a plain file name, got {output_filename!r}")

    return RegionConfig(
        region_id=region_id,
        name=str(region.get("name", "")),
        boundary_type=btype,
        polygon=polygon,
        bbox=bbox,
        buffer_m=buffer_m,
        network_type=str(_require(osm, "network_type", "osm")),
        snapshot_date=snapshot,
        truncate_by_edge=bool(osm.get("truncate_by_edge", True)),
        extra_way_tags=[str(t) for t in osm.get("extra_way_tags") or []],
        extra_node_tags=[str(t) for t in osm.get("extra_node_tags") or []],
        output_dir=output_dir,
        output_filename=output_filename,
    )


# Backwards-compatible alias for callers migrating from SCRUM-5's CLI module
load_config = load_region_config


def load_netconvert_boundary(pilot_config_path: Path) -> str:
    """Read `region.boundary` (unbuffered) from `pilot_region.yaml` as 'lon,lat,lon,lat,...'.

    Note: `buffer_m` in `pilot_region.yaml` is only for the OSMnx download step;
    `netconvert` clips against the exact unbuffered polygon.
    """
    if not pilot_config_path.is_file():
        raise FileNotFoundError(f"Pilot region config not found: {pilot_config_path}")

    raw = yaml.safe_load(pilot_config_path.read_text(encoding="utf-8")) or {}
    boundary = (raw.get("region") or {}).get("boundary") or {}
    btype = boundary.get("type")

    if btype == "polygon":
        pts = boundary.get("polygon")
        if not isinstance(pts, list) or len(pts) < 4:
            raise ValueError(
                f"{pilot_config_path}: region.boundary.polygon must contain at least 4 [lon, lat] points"
            )
        pairs: list[str] = []
        for idx, pt in enumerate(pts):
            if not (isinstance(pt, list) and len(pt) == 2):
                raise ValueError(f"{pilot_config_path}: region.boundary.polygon[{idx}] must be [lon, lat]")
            lon, lat = float(pt[0]), float(pt[1])
            pairs.append(f"{lon:.6f},{lat:.6f}")
        return ",".join(pairs)

    if btype == "bbox":
        bbox = boundary.get("bbox") or {}
        west = float(bbox["west"])
        south = float(bbox["south"])
        east = float(bbox["east"])
        north = float(bbox["north"])
        return f"{west:.6f},{south:.6f},{east:.6f},{north:.6f}"

    raise ValueError(f"{pilot_config_path}: unsupported region.boundary.type={btype!r}")


# --------------------------------------------------------------------------- OSMnx download (SCRUM-5)


def configure_osmnx(cfg: RegionConfig, cache_dir: Path, use_cache: bool) -> None:
    """Configure OSMnx for a reproducible Overpass attic query."""
    import osmnx as ox

    # Required by save_graph_xml: each way is kept as a single edge in its OSM direction
    ox.settings.all_oneway = True
    ox.settings.useful_tags_way = sorted(set(ox.settings.useful_tags_way) | set(cfg.extra_way_tags))
    ox.settings.useful_tags_node = sorted(set(ox.settings.useful_tags_node) | set(cfg.extra_node_tags))
    # Pin Overpass to the OSM state at a fixed date
    ox.settings.overpass_settings = '[out:json][timeout:{timeout}]{maxsize}[date:"' + cfg.snapshot_date + '"]'
    ox.settings.use_cache = use_cache
    ox.settings.cache_folder = str(cache_dir)
    ox.settings.log_console = False


def build_boundary(cfg: RegionConfig) -> Any:
    """Convert the configured boundary (polygon or bbox) to a WGS84 shapely polygon, applying buffer_m."""
    import osmnx as ox
    from shapely.geometry import Polygon, box

    poly = Polygon(cfg.polygon) if cfg.boundary_type == "polygon" else box(*cfg.bbox)  # type: ignore[arg-type]
    if not poly.is_valid:
        raise ConfigError("region.boundary is invalid (the polygon may self-intersect)")
    if cfg.buffer_m > 0:
        # Project to local UTM so the buffer is in meters, then project back to WGS84
        projected, crs = ox.projection.project_geometry(poly)
        poly, _ = ox.projection.project_geometry(
            projected.buffer(cfg.buffer_m, join_style="mitre"),
            crs=crs,
            to_latlong=True,
        )
    return poly


def download_graph(cfg: RegionConfig) -> Any:
    """Download the unsimplified road graph for `cfg` from Overpass via OSMnx."""
    import osmnx as ox

    return ox.graph_from_polygon(
        build_boundary(cfg),
        network_type=cfg.network_type,
        simplify=False,  # writing .osm requires an unsimplified graph; netconvert also prefers raw geometry
        retain_all=False,
        truncate_by_edge=cfg.truncate_by_edge,
    )


def normalize_osm_xml_bytes(raw_xml: bytes, timestamp: str) -> bytes:
    """Make OSMnx's XML output byte-deterministic with LF line endings.

    OSMnx stamps every element with the current run time, and its tag/attribute
    order depends on Python set iteration order (hash seed). This sets every
    timestamp to the snapshot date and sorts attributes and `<tag>` elements by key.
    """
    root = ET.fromstring(raw_xml)
    tree = ET.ElementTree(root)
    for el in root.iter():
        if "timestamp" in el.attrib:
            el.set("timestamp", timestamp)
        el.attrib = dict(sorted(el.attrib.items()))
    for el in root:
        if el.tag in ("node", "way"):
            tags = [c for c in el if c.tag == "tag"]
            others = [c for c in el if c.tag != "tag"]
            el[:] = others + sorted(tags, key=lambda t: t.get("k", ""))
    ET.indent(tree, space="  ")
    buf = io.BytesIO()
    tree.write(buf, encoding="utf-8", xml_declaration=True)
    return buf.getvalue().replace(b"\r\n", b"\n")


def _detect_osmnx_version() -> str:
    try:
        return pkg_version("osmnx")
    except PackageNotFoundError:
        return "unknown"


def write_osm_extract(
    graph: Any,
    *,
    cfg: RegionConfig,
    pilot_config_path: Path,
    osm_path: Path,
) -> dict[str, Any]:
    """Serialize an OSMnx graph to a normalized `.osm` file and write its `.meta.json` atomically."""
    import osmnx as ox

    with tempfile.TemporaryDirectory() as td:
        raw_tmp = Path(td) / osm_path.name
        ox.io.save_graph_xml(graph, filepath=raw_tmp)
        normalized_bytes = normalize_osm_xml_bytes(raw_tmp.read_bytes(), cfg.snapshot_date)

    atomic_write_bytes(osm_path, normalized_bytes)

    osm_meta: dict[str, Any] = {
        "region_id": cfg.region_id,
        "region_name": cfg.name,
        "file": osm_path.name,
        "sha256": sha256_of(osm_path),
        "size_bytes": osm_path.stat().st_size,
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "boundary": {
            "type": cfg.boundary_type,
            "polygon": [list(pt) for pt in cfg.polygon] if cfg.polygon is not None else None,
            "bbox": list(cfg.bbox) if cfg.bbox is not None else None,
            "buffer_m": cfg.buffer_m,
        },
        "network_type": cfg.network_type,
        "osm_snapshot_date": cfg.snapshot_date,
        "config_sha256": sha256_of_text(pilot_config_path),
        "osmnx_version": _detect_osmnx_version(),
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "attribution": OSM_ATTRIBUTION,
    }
    osm_meta_path = osm_path.with_name(osm_path.name + ".meta.json")
    atomic_write_json(osm_meta_path, osm_meta)
    return osm_meta


# --------------------------------------------------------------------------- SUMO netconvert (SCRUM-6)


def normalize_net_xml_header(
    text: str,
    *,
    snapshot_date: str,
    osm_name: str,
    out_name: str,
    type_names: str | None = None,
) -> str:
    """Normalize non-deterministic timestamp, machine-specific paths, and line endings (LF)."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _GENERATED_ON_RE.sub(rf"\g<1>{snapshot_date}\g<3>", normalized, count=1)
    normalized = _OSM_ATTR_RE.sub(rf"\g<1>{osm_name}\g<3>", normalized, count=1)
    normalized = _OUT_ATTR_RE.sub(rf"\g<1>{out_name}\g<3>", normalized, count=1)
    if type_names is not None:
        normalized = _TYPE_ATTR_RE.sub(rf"\g<1>{type_names}\g<3>", normalized, count=1)
    return normalized


def _tarjan_scc_sizes(nodes: set[str], adj: dict[str, set[str]]) -> list[int]:
    """Compute strongly connected component sizes without external graph dependencies."""
    index_counter = 0
    stack: list[str] = []
    on_stack: set[str] = set()
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    sizes: list[int] = []

    for start in sorted(nodes):
        if start in indices:
            continue
        call_stack: list[tuple[str, list[str], int]] = [(start, sorted(adj.get(start, ())), 0)]
        indices[start] = lowlink[start] = index_counter
        index_counter += 1
        stack.append(start)
        on_stack.add(start)

        while call_stack:
            v, nbrs, i = call_stack[-1]
            if i < len(nbrs):
                call_stack[-1] = (v, nbrs, i + 1)
                w = nbrs[i]
                if w not in indices:
                    indices[w] = lowlink[w] = index_counter
                    index_counter += 1
                    stack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, sorted(adj.get(w, ())), 0))
                elif w in on_stack:
                    lowlink[v] = min(lowlink[v], indices[w])
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    lowlink[parent] = min(lowlink[parent], lowlink[v])
                if lowlink[v] == indices[v]:
                    comp_size = 0
                    while True:
                        w = stack.pop()
                        on_stack.remove(w)
                        comp_size += 1
                        if w == v:
                            break
                    sizes.append(comp_size)

    return sorted(sizes, reverse=True)


def _weakly_connected_components(nodes: set[str], adj: dict[str, set[str]]) -> int:
    undirected: dict[str, set[str]] = defaultdict(set)
    for u, nbrs in adj.items():
        for v in nbrs:
            undirected[u].add(v)
            undirected[v].add(u)
    seen: set[str] = set()
    count = 0
    for start in nodes:
        if start in seen:
            continue
        count += 1
        queue = [start]
        seen.add(start)
        while queue:
            cur = queue.pop()
            for nxt in undirected.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
    return count


def inspect_net_xml(net_path: Path) -> dict[str, Any]:
    """Extract segment, junction, traffic-light, connectivity, and direction statistics."""
    tree = ET.parse(net_path)
    root = tree.getroot()

    location = root.find("location")
    loc_attrib = location.attrib if location is not None else {}

    junction_coords: dict[str, tuple[float, float]] = {}
    junction_types: Counter[str] = Counter()
    dead_end_ids: list[str] = []
    internal_junctions = 0

    for j in root.findall("junction"):
        jtype = j.get("type", "")
        jid = j.get("id", "")
        if jtype == "internal":
            internal_junctions += 1
            continue
        junction_types[jtype] += 1
        junction_coords[jid] = (float(j.get("x", "0")), float(j.get("y", "0")))
        if jtype == "dead_end":
            dead_end_ids.append(jid)

    normal_edges = 0
    internal_edges = 0
    total_lanes = 0
    total_length_m = 0.0
    street_edge_counts: Counter[str] = Counter()
    highway_type_counts: Counter[str] = Counter()
    adj: dict[str, set[str]] = defaultdict(set)
    edge_nodes: set[str] = set()
    avenue_directions: dict[str, Counter[str]] = {
        "Lexington Avenue": Counter(),
        "3rd Avenue": Counter(),
        "Park Avenue": Counter(),
    }

    for e in root.findall("edge"):
        if e.get("function") == "internal":
            internal_edges += 1
            continue
        normal_edges += 1
        lanes = e.findall("lane")
        total_lanes += len(lanes)
        if lanes:
            total_length_m += float(lanes[0].get("length", "0"))
        name = e.get("name", "") or "(unnamed)"
        street_edge_counts[name] += 1
        etype = e.get("type", "") or "(untyped)"
        highway_type_counts[etype] += 1

        u = e.get("from", "")
        v = e.get("to", "")
        if u and v:
            adj[u].add(v)
            edge_nodes.add(u)
            edge_nodes.add(v)
            if name in avenue_directions and u in junction_coords and v in junction_coords:
                y0 = junction_coords[u][1]
                y1 = junction_coords[v][1]
                avenue_directions[name]["northbound" if y1 > y0 else "southbound"] += 1

    tl_logic_count = len(root.findall("tlLogic"))
    wcc = _weakly_connected_components(edge_nodes, adj)
    scc_sizes = _tarjan_scc_sizes(edge_nodes, adj)
    main_scc = scc_sizes[0] if scc_sizes else 0

    return {
        "total_edges": normal_edges,
        "internal_edges": internal_edges,
        "total_lanes": total_lanes,
        "total_length_m": round(total_length_m, 2),
        "total_length_km": round(total_length_m / 1000.0, 3),
        "total_junctions": sum(junction_types.values()),
        "internal_junctions": internal_junctions,
        "traffic_light_junctions": junction_types.get("traffic_light", 0),
        "tl_logic_count": tl_logic_count,
        "priority_junctions": junction_types.get("priority", 0),
        "dead_end_junctions": len(dead_end_ids),
        "dead_end_ids": sorted(dead_end_ids),
        "weakly_connected_components": wcc,
        "strongly_connected_component_sizes": scc_sizes,
        "main_scc_ratio": round(main_scc / len(edge_nodes), 3) if edge_nodes else 0.0,
        "proj_parameter": loc_attrib.get("projParameter", ""),
        "net_offset": loc_attrib.get("netOffset", ""),
        "conv_boundary": loc_attrib.get("convBoundary", ""),
        "orig_boundary": loc_attrib.get("origBoundary", ""),
        "highway_type_counts": dict(sorted(highway_type_counts.items())),
        "street_edge_counts": dict(sorted(street_edge_counts.items())),
        "avenue_directions": {k: dict(v) for k, v in avenue_directions.items() if v},
    }


def _read_osm_meta_if_present(osm_path: Path) -> dict[str, Any] | None:
    meta_path = osm_path.with_name(osm_path.name + ".meta.json")
    if meta_path.is_file():
        return json.loads(meta_path.read_text(encoding="utf-8"))
    return None


def _read_snapshot_date(osm_path: Path, pilot_config_path: Path | None = None) -> str:
    osm_meta = _read_osm_meta_if_present(osm_path)
    if osm_meta and osm_meta.get("osm_snapshot_date"):
        return str(osm_meta["osm_snapshot_date"])
    if pilot_config_path is not None and pilot_config_path.is_file():
        raw = yaml.safe_load(pilot_config_path.read_text(encoding="utf-8")) or {}
        snap = (raw.get("osm") or {}).get("snapshot_date")
        if snap:
            return str(snap)
    return "2026-10-01T00:00:00Z"


# --------------------------------------------------------------------------- manifest (HLD §3.4.4)


def build_manifest(
    *,
    cfg: RegionConfig,
    osm_path: Path,
    pilot_config_path: Path,
    net_meta: dict[str, Any],
    osm_meta: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Build the HLD §3.4.4 `base_network/manifest.json` dictionary (TH3 checksum + TH6 audit)."""
    resolved_osm_meta = osm_meta if osm_meta is not None else _read_osm_meta_if_present(osm_path)
    downloaded_at = (
        str(resolved_osm_meta["generated_at"])
        if resolved_osm_meta and resolved_osm_meta.get("generated_at")
        else cfg.snapshot_date
    )
    osmnx_version = (
        str(resolved_osm_meta["osmnx_version"])
        if resolved_osm_meta and resolved_osm_meta.get("osmnx_version")
        else _detect_osmnx_version()
    )

    boundary_dict: dict[str, Any] = {
        "type": cfg.boundary_type,
        "polygon": [list(pt) for pt in cfg.polygon] if cfg.polygon is not None else None,
        "bbox": (
            {
                "west": cfg.bbox[0],
                "south": cfg.bbox[1],
                "east": cfg.bbox[2],
                "north": cfg.bbox[3],
            }
            if cfg.bbox is not None
            else None
        ),
        "buffer_m": cfg.buffer_m,
    }

    topo = net_meta.get("topology") or {}
    ts = generated_at or net_meta.get("generated_at") or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    return {
        "schema_version": 1,
        "region": {
            "id": cfg.region_id,
            "name": cfg.name,
            "boundary": boundary_dict,
        },
        "source": {
            "provider": OSM_PROVIDER,
            "attribution": OSM_ATTRIBUTION,
            "network_type": cfg.network_type,
            "osm_snapshot_date": cfg.snapshot_date,
            "downloaded_at": downloaded_at,
            "osm_file": osm_path.name,
            "osm_sha256": net_meta["source_osm_sha256"],
            "osm_size_bytes": osm_path.stat().st_size,
        },
        "base_network": {
            "file": net_meta["file"],
            "sha256": net_meta["sha256"],
            "size_bytes": net_meta["size_bytes"],
            "total_edges": topo.get("total_edges", 0),
            "total_junctions": topo.get("total_junctions", 0),
            "traffic_light_junctions": topo.get("traffic_light_junctions", 0),
        },
        "configs": {
            "pilot_region_file": pilot_config_path.name,
            "pilot_region_sha256": net_meta["pilot_region_config_sha256"],
            "netccfg_file": net_meta["netccfg_file"],
            "netccfg_sha256": net_meta["netccfg_sha256"],
            "typemap_file": net_meta["typemap_file"],
            "typemap_sha256": net_meta["typemap_sha256"],
        },
        "versions": {
            "osmnx": osmnx_version,
            "sumo_netconvert": net_meta["netconvert_version"],
        },
        "generated_at": str(ts),
    }


def write_manifest(manifest_path: Path, manifest: dict[str, Any]) -> None:
    """Write `manifest.json` atomically with LF line endings."""
    atomic_write_json(manifest_path, manifest)


# --------------------------------------------------------------------------- pipeline steps


def check_existing_outputs(paths: list[Path], *, force: bool) -> None:
    """Guard against overwriting immutable base network files without `--force` (HLD §3.5.2)."""
    if force:
        return
    existing = [p for p in paths if p.exists()]
    if existing:
        joined = ", ".join(str(p) for p in existing)
        raise FileExistsError(
            f"Base network files already exist ({joined}). "
            "Refusing to modify existing files; pass --force to overwrite."
        )


def _prepare_netconvert_typemap(typemap_path: Path | None) -> tuple[list[str], str | None]:
    if typemap_path is None:
        return [], None
    sumo_home = find_sumo_home()
    base_osm_typemap = sumo_home / "data" / "typemap" / "osmNetconvert.typ.xml"
    if not base_osm_typemap.is_file():
        raise FileNotFoundError(f"SUMO default OSM typemap not found: {base_osm_typemap}")
    return (
        ["--type-files", f"{base_osm_typemap},{typemap_path}"],
        f"{base_osm_typemap.name},{typemap_path.name}",
    )


def build_base_network(
    *,
    osm_path: Path,
    netccfg_path: Path,
    out_path: Path,
    pilot_config_path: Path,
    typemap_path: Path | None = None,
    force: bool = False,
    osm_meta: dict[str, Any] | None = None,
    manifest_path: Path | None = None,
    write_manifest_file: bool = True,
) -> dict[str, Any]:
    """Run netconvert, normalize to LF, verify topology, and write `base.net.xml`, `.meta.json`, and `manifest.json` atomically."""
    if not osm_path.is_file():
        raise FileNotFoundError(f"Source OSM file not found: {osm_path}")
    if not netccfg_path.is_file():
        raise FileNotFoundError(f"netconvert config not found: {netccfg_path}")
    if not pilot_config_path.is_file():
        raise FileNotFoundError(f"Pilot region config not found: {pilot_config_path}")
    if typemap_path is not None and not typemap_path.is_file():
        raise FileNotFoundError(f"Speed typemap config not found: {typemap_path}")

    resolved_manifest_path = manifest_path or (out_path.parent / MANIFEST_FILENAME)
    targets = [out_path, resolved_manifest_path] if write_manifest_file else [out_path]
    check_existing_outputs(targets, force=force)

    boundary_arg = load_netconvert_boundary(pilot_config_path)
    type_args, type_names = _prepare_netconvert_typemap(typemap_path)
    extra_args = ["--keep-edges.in-geo-boundary", boundary_arg, *type_args]

    netconvert_bin = find_sumo_binary("netconvert")
    netconvert_version = get_binary_version(netconvert_bin)
    snapshot_date = _read_snapshot_date(osm_path, pilot_config_path)

    with tempfile.TemporaryDirectory() as td:
        raw_out = Path(td) / out_path.name
        res = run_netconvert(
            netccfg_path,
            osm_file=osm_path,
            output_file=raw_out,
            extra_args=extra_args,
        )
        # read_text converts any Windows CRLF to '\n'; atomic_write_text preserves '\n' byte-for-byte.
        raw_text = raw_out.read_text(encoding="utf-8")

    normalized_text = normalize_net_xml_header(
        raw_text,
        snapshot_date=snapshot_date,
        osm_name=osm_path.name,
        out_name=out_path.name,
        type_names=type_names,
    )
    atomic_write_text(out_path, normalized_text)

    warnings = [line.strip() for line in res.stderr.splitlines() if "Warning:" in line]
    topology = inspect_net_xml(out_path)
    topology["warnings"] = warnings
    generated_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    meta: dict[str, Any] = {
        "file": out_path.name,
        "sha256": sha256_of(out_path),
        "size_bytes": out_path.stat().st_size,
        "source_osm_file": osm_path.name,
        "source_osm_sha256": sha256_of(osm_path),
        "netccfg_file": netccfg_path.name,
        "netccfg_sha256": sha256_of_text(netccfg_path),
        "pilot_region_config_sha256": sha256_of_text(pilot_config_path),
        "typemap_file": typemap_path.name if typemap_path is not None else None,
        "typemap_sha256": sha256_of_text(typemap_path) if typemap_path is not None else None,
        "netconvert_version": netconvert_version,
        "topology": topology,
        "generated_at": generated_at,
    }

    meta_path = out_path.with_name(out_path.name + ".meta.json")
    atomic_write_json(meta_path, meta)

    if write_manifest_file:
        cfg = load_region_config(pilot_config_path)
        manifest = build_manifest(
            cfg=cfg,
            osm_path=osm_path,
            pilot_config_path=pilot_config_path,
            net_meta=meta,
            osm_meta=osm_meta,
            generated_at=generated_at,
        )
        write_manifest(resolved_manifest_path, manifest)

    return meta


def bootstrap_network(
    *,
    layout: DataLayout,
    pilot_config_path: Path = DEFAULT_PILOT_CONFIG,
    netccfg_path: Path = DEFAULT_NETCCFG,
    typemap_path: Path | None = DEFAULT_TYPEMAP,
    force: bool = False,
    use_cache: bool = True,
) -> dict[str, Any]:
    """Run the complete HLD §3.2.4 bootstrap flow into `layout.base_network_dir()`.

    1. Validate configuration, SUMO tools, and target immutability (`--force` guard) before
       making any external Overpass request or writing to disk.
    2. Download the pilot OSM extract via OSMnx and write `<region_id>.osm` + `.meta.json` atomically.
    3. Convert `<region_id>.osm` to `base.net.xml` via `auris.sumo.cli.run_netconvert` and write
       `base.net.xml`, `base.net.xml.meta.json`, and `manifest.json` atomically.
    """
    cfg = load_region_config(pilot_config_path)
    if not netccfg_path.is_file():
        raise FileNotFoundError(f"netconvert config not found: {netccfg_path}")
    if typemap_path is not None and not typemap_path.is_file():
        raise FileNotFoundError(f"Speed typemap config not found: {typemap_path}")

    base_dir = layout.base_network_dir()
    osm_path = base_dir / cfg.output_filename
    net_path = base_dir / BASE_NET_FILENAME
    manifest_path = base_dir / MANIFEST_FILENAME

    # Refuse upfront before hitting the network or touching disk if any output already exists
    check_existing_outputs([osm_path, net_path, manifest_path], force=force)

    # Fail fast before downloading if SUMO netconvert or its base typemap is missing
    find_sumo_binary("netconvert")
    _prepare_netconvert_typemap(typemap_path)

    log.info(
        "Downloading pilot region '%s' (%s), boundary=%s, snapshot=%s",
        cfg.region_id,
        cfg.name,
        cfg.boundary_type,
        cfg.snapshot_date,
    )
    cache_dir = layout.root / ".cache" / "osmnx"
    configure_osmnx(cfg, cache_dir=cache_dir, use_cache=use_cache)
    graph = download_graph(cfg)
    log.info("OSM graph downloaded: %d nodes, %d edges", graph.number_of_nodes(), graph.number_of_edges())

    osm_meta = write_osm_extract(
        graph,
        cfg=cfg,
        pilot_config_path=pilot_config_path,
        osm_path=osm_path,
    )
    log.info("Wrote OSM extract: %s (%d bytes, sha256=%s)", osm_path, osm_meta["size_bytes"], osm_meta["sha256"])

    net_meta = build_base_network(
        osm_path=osm_path,
        netccfg_path=netccfg_path,
        out_path=net_path,
        pilot_config_path=pilot_config_path,
        typemap_path=typemap_path,
        force=True,
        osm_meta=osm_meta,
        manifest_path=manifest_path,
        write_manifest_file=True,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    log.info(
        "Wrote base network: %s (%d bytes, sha256=%s, %d edges, %d junctions)",
        net_path,
        net_meta["size_bytes"],
        net_meta["sha256"],
        net_meta["topology"]["total_edges"],
        net_meta["topology"]["total_junctions"],
    )
    log.info("Wrote manifest: %s", manifest_path)
    return manifest

"""Convert a SUMO `.net.xml` road network into WGS84 GeoJSON layers (SCRUM-19, SCRUM-31; HLD AS3/AS1).

`net_to_network_layers()` is called by `GET /api/network` to return both
`{edges: FeatureCollection, nodes: FeatureCollection}` from a single `sumolib` parse; the map
loads only this endpoint (SCRUM-33). `net_to_geojson()` is used by
`python -m auris.cli.export_geojson` to write the edges to a file for manual inspection.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import sumolib

from auris.domain.network import JunctionType, ms_to_kmh
from auris.storage.atomic import atomic_write_text


def _is_internal_edge(edge: Any) -> bool:
    """Return True for SUMO internal/special junction edges."""
    if edge.isSpecial():
        return True
    if edge.getFunction() == "internal":
        return True
    return str(edge.getID()).startswith(":")


def _is_internal_node(node: Any) -> bool:
    """Return True for SUMO internal junction helper nodes."""
    if str(node.getType() or "").lower() == "internal":
        return True
    return str(node.getID()).startswith(":")


def _map_junction_type(raw_type: str, *, is_roundabout: bool) -> str:
    """Map SUMO junction `type` attribute onto `auris.domain.network.JunctionType`."""
    if is_roundabout:
        return JunctionType.ROUNDABOUT.value
    lowered = (raw_type or "").lower()
    if "traffic_light" in lowered:
        return JunctionType.TRAFFIC_LIGHT.value
    if "dead_end" in lowered:
        return JunctionType.DEAD_END.value
    return JunctionType.PRIORITY.value


def _deduplicate_coords(coords: list[list[float]]) -> list[list[float]]:
    out: list[list[float]] = []
    for pt in coords:
        if not out or out[-1] != pt:
            out.append(pt)
    return out


def _build_edge_features(
    net: Any,
    *,
    include_junctions: bool,
    precision: int,
) -> list[dict[str, Any]]:
    features: list[dict[str, Any]] = []
    edges = sorted(net.getEdges(), key=lambda e: str(e.getID()))

    for edge in edges:
        if _is_internal_edge(edge):
            continue

        raw_shape = edge.getShape(includeJunctions=include_junctions)
        if not raw_shape or len(raw_shape) < 2:
            raw_shape = edge.getShape()

        wgs84_coords: list[list[float]] = []
        for x, y in raw_shape:
            lon, lat = net.convertXY2LonLat(x, y)
            wgs84_coords.append([round(float(lon), precision), round(float(lat), precision)])

        wgs84_coords = _deduplicate_coords(wgs84_coords)
        if len(wgs84_coords) < 2:
            # Extremely short edges (<0.2 m) can collapse after rounding; fall back to unrounded endpoints
            lon0, lat0 = net.convertXY2LonLat(*raw_shape[0])
            lon1, lat1 = net.convertXY2LonLat(*raw_shape[-1])
            wgs84_coords = [[float(lon0), float(lat0)], [float(lon1), float(lat1)]]

        edge_id = str(edge.getID())
        lane_count = int(edge.getLaneNumber())
        speed_ms = round(float(edge.getSpeed()), 2)
        speed_kmh = round(ms_to_kmh(speed_ms), 1)

        features.append(
            {
                "type": "Feature",
                "id": edge_id,
                "geometry": {
                    "type": "LineString",
                    "coordinates": wgs84_coords,
                },
                "properties": {
                    "edgeId": edge_id,
                    "fromNode": str(edge.getFromNode().getID()),
                    "toNode": str(edge.getToNode().getID()),
                    "lanes": lane_count,
                    "laneCount": lane_count,
                    "speed": speed_ms,
                    "speedKmh": speed_kmh,
                    "speedLimit": speed_kmh,
                    "length": round(float(edge.getLength()), 2),
                    "name": str(edge.getName() or ""),
                    "highway": str(edge.getType() or ""),
                },
            }
        )

    return features


def _build_node_features(net: Any, *, precision: int) -> list[dict[str, Any]]:
    roundabout_nodes: set[str] = set()
    for rb in net.getRoundabouts():
        for n in rb.getNodes():
            roundabout_nodes.add(n if isinstance(n, str) else str(n.getID()))

    features: list[dict[str, Any]] = []
    nodes = sorted(net.getNodes(), key=lambda n: str(n.getID()))

    for node in nodes:
        if _is_internal_node(node):
            continue

        node_id = str(node.getID())
        coord = node.getCoord()
        lon, lat = net.convertXY2LonLat(coord[0], coord[1])
        junction_type = _map_junction_type(
            str(node.getType() or ""),
            is_roundabout=node_id in roundabout_nodes,
        )
        incoming_ids = sorted(str(e.getID()) for e in node.getIncoming() if not _is_internal_edge(e))
        outgoing_ids = sorted(str(e.getID()) for e in node.getOutgoing() if not _is_internal_edge(e))

        features.append(
            {
                "type": "Feature",
                "id": node_id,
                "geometry": {
                    "type": "Point",
                    "coordinates": [round(float(lon), precision), round(float(lat), precision)],
                },
                "properties": {
                    "nodeId": node_id,
                    "junctionType": junction_type,
                    "incomingEdges": incoming_ids,
                    "outgoingEdges": outgoing_ids,
                },
            }
        )

    return features


def net_to_network_layers(
    net_path: Path | str,
    *,
    include_junctions: bool = True,
    precision: int = 6,
) -> dict[str, Any]:
    """Read a SUMO `.net.xml` file once and return `{edges: FeatureCollection, nodes: FeatureCollection}`."""
    path = Path(net_path)
    if not path.is_file():
        raise FileNotFoundError(f"SUMO network file not found: {path}")

    net = sumolib.net.readNet(str(path), withInternal=False)
    return {
        "edges": {
            "type": "FeatureCollection",
            "features": _build_edge_features(net, include_junctions=include_junctions, precision=precision),
        },
        "nodes": {
            "type": "FeatureCollection",
            "features": _build_node_features(net, precision=precision),
        },
    }


def net_to_geojson(
    net_path: Path | str,
    *,
    include_junctions: bool = True,
    precision: int = 6,
) -> dict[str, Any]:
    """Read a SUMO `.net.xml` file via `sumolib` and return the edges WGS84 GeoJSON FeatureCollection."""
    return net_to_network_layers(
        net_path,
        include_junctions=include_junctions,
        precision=precision,
    )["edges"]


def export_network_geojson(
    net_path: Path | str,
    output_path: Path | str,
    *,
    include_junctions: bool = True,
    precision: int = 6,
) -> dict[str, Any]:
    """Convert `net_path` edges to GeoJSON and write atomically to `output_path`."""
    geojson = net_to_geojson(
        net_path,
        include_junctions=include_junctions,
        precision=precision,
    )

    text = json.dumps(geojson, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    atomic_write_text(output_path, text)
    return geojson

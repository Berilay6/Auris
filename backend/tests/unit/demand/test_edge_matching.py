"""SCRUM-28: matching count points to base.net.xml edges and the capacity rule."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
import sumolib

from auris.demand.cleaning import (
    LANE_CAPACITY_VEH_H,
    OUTPUT_COLUMNS,
    RAW_COLUMNS,
    assign_edges,
    clean_counts,
    edge_bearing,
    grid_direction,
    load_network,
    match_edge,
    read_raw_counts,
    region_ring,
)
from auris.network.bootstrap import load_region_config

TESTS_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = TESTS_DIR.parents[1]
FIXTURE = TESTS_DIR / "fixtures" / "atvc_counts.sample.csv"
BASE_NET = REPO_ROOT / "auris-data" / "base_network" / "base.net.xml"
REGION = load_region_config(REPO_ROOT / "config" / "pilot_region.yaml")
RING = region_ring(REGION)

# Real count points of the raw file (State Plane feet) and the edge each must get.
PARK_60TH_59TH = (992651.6, 217358.4)  # segment 139555, Park Ave between E 59th and E 60th
PARK_61ST = (992835.8, 217553.6)  # segment 158736, Park Ave at E 61st
LEX_49TH = (991756.2460812922, 214618.41246538094)  # segment 35973, Lexington at E 49th
E54TH = (992202.5, 215918.8)  # segment 165408, E 54th St (one-way east)
E49TH = (991564.187715397, 214782.16166208166)  # segment 127616, E 49th St (one-way west)


@pytest.fixture(scope="module")
def net() -> sumolib.net.Net:
    return load_network(BASE_NET)


def _raw(point: tuple[float, float], direction: str, volumes: list[int]) -> pd.DataFrame:
    rows = [
        {
            "requestid": "1", "boro": "Manhattan", "yr": "2018", "m": "11", "d": "1",
            "hh": str(7 + i // 4), "mm": str(i % 4 * 15), "vol": str(vol), "segmentid": "1",
            "wktgeom": f"POINT ({point[0]} {point[1]})", "street": "TEST", "fromst": "",
            "tost": "", "direction": direction,
        }
        for i, vol in enumerate(volumes)
    ]
    return pd.DataFrame(rows, columns=list(RAW_COLUMNS), dtype=str)


def _dropped(report) -> dict[str, int]:
    return {result.rule: result.dropped for result in report.rules}


# --------------------------------------------------------------------------- direction


@pytest.mark.parametrize(
    ("bearing", "direction"),
    [
        (28, "NB"), (30, "NB"), (0, "NB"), (73, "NB"),
        (75, "EB"), (118, "EB"), (120, "EB"),
        (208, "SB"), (210, "SB"),
        (298, "WB"), (300, "WB"), (340, "WB"),
    ],
)
def test_grid_direction(bearing: float, direction: str) -> None:
    assert grid_direction(bearing) == direction


def test_every_network_edge_runs_along_the_grid(net: sumolib.net.Net) -> None:
    # The 29 degree grid angle is right: every edge is within 20 degrees of a grid axis.
    # Slip lanes (highway.primary_link, e.g. 993383311 at 3rd Ave & E 58th St) run diagonally.
    for edge in net.getEdges():
        if edge.getType() == "highway.primary_link":
            continue
        off_axis = (edge_bearing(edge) - 29) % 90
        assert min(off_axis, 90 - off_axis) < 20, edge.getID()


# --------------------------------------------------------------------------- match_edge


@pytest.mark.parametrize(
    ("point", "direction", "edge_id", "street"),
    [
        # The nearest edge (0 m) is the south-bound roadway; the north-bound one is 18 m away.
        (PARK_60TH_59TH, "NB", "1537171332#0", "Park Avenue"),
        (PARK_60TH_59TH, "SB", "1499246905#0", "Park Avenue"),
        (PARK_61ST, "NB", "1523390073#0", "Park Avenue"),
        (PARK_61ST, "SB", "1499498641#0", "Park Avenue"),
        (LEX_49TH, "SB", "458180187#0", "Lexington Avenue"),
        (E54TH, "EB", "226041011#1", "East 54th Street"),
        (E49TH, "WB", "458180186#0", "East 49th Street"),
    ],
)
def test_match_edge_picks_the_nearest_edge_of_the_count_direction(
    net: sumolib.net.Net, point: tuple[float, float], direction: str, edge_id: str, street: str
) -> None:
    edge, distance = match_edge(net, *point, direction)
    assert edge is not None and edge.getID() == edge_id
    assert edge.getName() == street
    assert grid_direction(edge_bearing(edge)) == direction
    assert distance is not None and 0 <= distance <= 25


def test_match_edge_finds_nothing_beyond_the_distance_limit(net: sumolib.net.Net) -> None:
    assert match_edge(net, *PARK_60TH_59TH, "NB", max_distance_m=10) == (None, None)
    assert match_edge(net, 980000.0, 200000.0, "NB") == (None, None)  # far outside the map


# --------------------------------------------------------------------------- assign_edges


def test_fixture_rows_all_get_an_existing_edge_of_their_direction(net: sumolib.net.Net) -> None:
    clean, report = clean_counts(read_raw_counts(FIXTURE), RING, REGION.buffer_m)
    rows_before = len(clean)
    out = assign_edges(clean, net, report)

    assert tuple(out.columns) == OUTPUT_COLUMNS
    assert _dropped(report)["unmatched"] == 0
    assert _dropped(report)["over_capacity"] == 0
    assert len(out) == rows_before == report.rows_out
    assert out["edgeId"].notna().all()
    for edge_id, direction in out[["edgeId", "direction"]].drop_duplicates().itertuples(index=False):
        assert net.hasEdge(edge_id)
        assert grid_direction(edge_bearing(net.getEdge(edge_id))) == direction

    keys = zip(out["segmentId"], out["direction"], strict=True)
    by_point = dict(zip(keys, out["edgeId"], strict=True))
    assert by_point == {
        (35973, "SB"): "458180187#0",
        (158736, "NB"): "1523390073#0",
        (158736, "SB"): "1499498641#0",
    }
    assert [(m["segmentId"], m["direction"], m["edgeId"]) for m in report.matches] == [
        (35973, "SB", "458180187#0"),
        (158736, "NB", "1523390073#0"),
        (158736, "SB", "1499498641#0"),
    ]


def test_rows_without_an_edge_are_dropped_and_counted(net: sumolib.net.Net) -> None:
    clean, report = clean_counts(_raw(PARK_60TH_59TH, "NB", [100, 110]), RING, REGION.buffer_m)
    out = assign_edges(clean, net, report, max_distance_m=10)
    assert out.empty and tuple(out.columns) == OUTPUT_COLUMNS
    assert _dropped(report)["unmatched"] == 2
    assert report.matches == [
        {"segmentId": 1, "direction": "NB", "street": "TEST", "edgeId": None,
         "edgeName": None, "distanceM": None}
    ]


def test_volume_above_the_edge_capacity_is_dropped(net: sumolib.net.Net) -> None:
    lanes = net.getEdge("1537171332#0").getLaneNumber()
    limit = lanes * LANE_CAPACITY_VEH_H // 4
    clean, report = clean_counts(
        _raw(PARK_60TH_59TH, "NB", [limit, limit + 1, 100]), RING, REGION.buffer_m
    )
    out = assign_edges(clean, net, report)
    assert _dropped(report)["over_capacity"] == 1
    assert sorted(out["volume"]) == [100, limit]


def test_report_rules_keep_their_order(net: sumolib.net.Net) -> None:
    clean, report = clean_counts(read_raw_counts(FIXTURE), RING, REGION.buffer_m)
    assign_edges(clean, net, report)
    assert [r.rule for r in report.rules] == [
        "missing_or_invalid", "outside_region", "duplicate", "zero_run", "unmatched", "over_capacity",
    ]

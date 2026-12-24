"""Cleaning of the NYC traffic counts (SCRUM-28; HLD AS4, TH6, R2).

Input: the raw "Automated Traffic Volume Counts" CSV of NYC DOT (NYC Open Data
dataset 7ym2-wayt), as downloaded by `scripts/scrum8_explore.py` into
`demand/sources/atvc_pilot_raw.csv`. One row is the number of vehicles that
passed one count point (`segmentid`) in one direction during one 15-minute
interval.

`clean_counts()` applies the rules below in this order. Every rule counts the
rows it drops and logs the number (TH6), so the meta file can say why each row
is gone:

1. ``missing_or_invalid``: a required value is empty or not a number, the
   date or time does not exist, the volume is negative, the direction is not
   NB/SB/EB/WB, or the point geometry cannot be read.
2. ``outside_region``: the count point is neither inside the pilot polygon of
   `config/pilot_region.yaml` nor within ``buffer_m`` of its edge. This is the
   selection SCRUM-8 used (15 count points).
3. ``duplicate``: a second row for the same point, direction and interval.
   The first one is kept.
4. ``zero_run``: 4 or more zero volumes in a row (1 hour or more) at the same
   point and direction. A street in Midtown is never empty for an hour, so
   this is a recorder outage, not traffic. Single zeros are kept: they can be
   real at night.

Geometry is computed in NY State Plane (EPSG:2263, US feet), the CRS of the
raw `wktgeom` column.

`assign_edges()` then joins every count point and direction to one edge of
`base.net.xml` and applies two more rules:

5. ``unmatched``: no edge of the count's direction lies within
   ``MAX_MATCH_DISTANCE_M`` of the count point.
6. ``over_capacity``: the volume is more than the edge can carry in 15
   minutes (lanes x ``LANE_CAPACITY_VEH_H`` / 4), so it is a recorder error.

An edge's direction is the bearing from its first to its last shape point,
turned by the Manhattan grid angle (``GRID_ANGLE_DEG``) and rounded to the
nearest of NB/EB/SB/WB. Park Avenue has a separate roadway for each direction,
so the nearest edge is often the wrong one: the direction decides first, the
distance second.
"""

from __future__ import annotations

import logging
import math
import re
import warnings
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import sumolib
from pyproj import Transformer

from auris.network.bootstrap import RegionConfig, load_region_config, sha256_of
from auris.network.copy_manager import BASE_NETWORK_FILE, _read_verified_base_network
from auris.storage.atomic import atomic_write_json, atomic_write_text
from auris.storage.layout import DataLayout

log = logging.getLogger("auris.demand.cleaning")

SOURCE_DATASET = "NYC DOT Automated Traffic Volume Counts (NYC Open Data 7ym2-wayt)"
SOURCE_URL = "https://data.cityofnewyork.us/d/7ym2-wayt"
RAW_FILENAME = "atvc_pilot_raw.csv"

RAW_COLUMNS = (
    "requestid", "boro", "yr", "m", "d", "hh", "mm", "vol",
    "segmentid", "wktgeom", "street", "fromst", "tost", "direction",
)
DIRECTIONS = ("NB", "SB", "EB", "WB")
INTERVAL_MINUTES = 15
INTERVALS_PER_DAY = 24 * 60 // INTERVAL_MINUTES
ZERO_RUN_MIN = 4  # 4 x 15 min = 1 hour

STATE_PLANE_CRS = "EPSG:2263"
FT_PER_M = 3.28084

# Manhattan's avenues run about 29 degrees east of north (checked on base.net.xml:
# avenue edges point to 28-30 and 208-210 degrees, streets to 118-120 and 298-300).
GRID_ANGLE_DEG = 29.0
MAX_MATCH_DISTANCE_M = 50.0
LANE_CAPACITY_VEH_H = 1800  # saturation flow of one lane, vehicles per hour

RULE_DESCRIPTIONS = {
    "missing_or_invalid": (
        "Empty or non-numeric value, impossible date or time, negative volume, "
        "unknown direction or unreadable point"
    ),
    "outside_region": "Count point outside the pilot polygon plus buffer_m",
    "duplicate": "Second row for the same point, direction and 15-minute interval",
    "zero_run": f"{ZERO_RUN_MIN} or more zero volumes in a row (recorder outage)",
    "unmatched": f"No edge of the count's direction within {MAX_MATCH_DISTANCE_M:g} m",
    "over_capacity": (
        f"Volume above the edge's capacity (lanes x {LANE_CAPACITY_VEH_H} veh/h, per 15 minutes)"
    ),
}

# Columns of the cleaned table, before edge matching.
CLEAN_COLUMNS = (
    "segmentId", "direction", "date", "hour", "minute", "volume", "street", "xFt", "yFt",
)
# Columns of counts_clean.csv.
OUTPUT_COLUMNS = (
    "edgeId", "segmentId", "direction", "date", "hour", "minute", "volume", "matchDistanceM",
)

_POINT_RE = re.compile(r"^\s*POINT\s*\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s*\)\s*$", re.IGNORECASE)


class RawSchemaError(ValueError):
    """The raw CSV does not have the columns of the 7ym2-wayt dataset."""


@dataclass(frozen=True)
class RuleResult:
    rule: str
    description: str
    dropped: int


@dataclass
class CleaningReport:
    rows_in: int
    rules: list[RuleResult] = field(default_factory=list)
    rows_out: int = 0
    partial_days: int = 0  # point-direction-days with fewer than 96 intervals
    date_min: str | None = None
    date_max: str | None = None
    # One entry per count point and direction: which edge it got (for the meta file).
    matches: list[dict[str, Any]] = field(default_factory=list)

    def drop(self, rule: str, dropped: int) -> None:
        self.rules.append(RuleResult(rule, RULE_DESCRIPTIONS[rule], dropped))
        log.info("rule %s dropped %d rows", rule, dropped)


# --------------------------------------------------------------------------- reading


def read_raw_counts(path: Path) -> pd.DataFrame:
    """Read the raw CSV as text columns and check that every expected column is there."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = [c for c in RAW_COLUMNS if c not in raw.columns]
    if missing:
        raise RawSchemaError(f"{path.name}: missing columns {missing}")
    return raw


def parse_point(wkt: str) -> tuple[float, float] | None:
    """`POINT (x y)` -> (x, y), or None when the text is not a point."""
    match = _POINT_RE.match(wkt or "")
    if not match:
        return None
    return float(match.group(1)), float(match.group(2))


# --------------------------------------------------------------------------- region


def region_ring(region: RegionConfig) -> list[tuple[float, float]]:
    """The pilot boundary as a [lon, lat] ring, for a polygon or a bbox region."""
    if region.polygon is not None:
        return list(region.polygon)
    assert region.bbox is not None
    west, south, east, north = region.bbox
    return [(west, south), (east, south), (east, north), (west, north), (west, south)]


def _to_state_plane(ring_lonlat: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    to_ft = Transformer.from_crs("EPSG:4326", STATE_PLANE_CRS, always_xy=True)
    ring = [to_ft.transform(lon, lat) for lon, lat in ring_lonlat]
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring = ring[:-1]
    return ring


def _inside(x: float, y: float, ring: Sequence[tuple[float, float]]) -> bool:
    """Ray casting: True when (x, y) is inside the ring."""
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, [*ring[1:], ring[0]], strict=True):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def _edge_distance(x: float, y: float, ring: Sequence[tuple[float, float]]) -> float:
    """Shortest distance from (x, y) to the ring's edges."""
    best = math.inf
    for (x1, y1), (x2, y2) in zip(ring, [*ring[1:], ring[0]], strict=True):
        dx, dy = x2 - x1, y2 - y1
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)))
    return best


def in_region(x: float, y: float, ring_ft: Sequence[tuple[float, float]], buffer_ft: float) -> bool:
    return _inside(x, y, ring_ft) or _edge_distance(x, y, ring_ft) <= buffer_ft


# --------------------------------------------------------------------------- cleaning


def _parse_values(raw: pd.DataFrame) -> pd.DataFrame:
    """Typed columns; a value that cannot be read becomes NaN / NaT."""
    out = pd.DataFrame(index=raw.index)
    for column in ("yr", "m", "d", "hh", "mm", "vol", "segmentid"):
        out[column] = pd.to_numeric(raw[column].str.strip(), errors="coerce")
    points = raw["wktgeom"].map(parse_point)
    out["xFt"] = points.map(lambda p: p[0] if p else math.nan)
    out["yFt"] = points.map(lambda p: p[1] if p else math.nan)
    out["direction"] = raw["direction"].str.strip().str.upper()
    out["street"] = raw["street"].str.strip()
    out["timestamp"] = pd.to_datetime(
        {"year": out["yr"], "month": out["m"], "day": out["d"], "hour": out["hh"], "minute": out["mm"]},
        errors="coerce",
    )
    return out


def _valid(values: pd.DataFrame) -> pd.Series:
    numbers = values[["yr", "m", "d", "hh", "mm", "vol", "segmentid", "xFt", "yFt"]]
    whole = (numbers[["yr", "m", "d", "hh", "mm", "vol", "segmentid"]] % 1 == 0).all(axis=1)
    return (
        numbers.notna().all(axis=1)
        & whole
        & values["timestamp"].notna()
        & values["hh"].between(0, 23)
        & (values["mm"] % INTERVAL_MINUTES == 0)
        & values["mm"].between(0, 59)
        & (values["vol"] >= 0)
        & values["direction"].isin(DIRECTIONS)
    )


def _zero_run_rows(df: pd.DataFrame) -> pd.Series:
    """True for rows inside a run of >= ZERO_RUN_MIN zeros at one point and direction.

    A run is broken by a non-zero volume or by a gap in time (a missing interval).
    `df` must be sorted by segmentId, direction, timestamp.
    """
    zero = df["volume"] == 0
    same_series = (df["segmentId"] == df["segmentId"].shift()) & (
        df["direction"] == df["direction"].shift()
    )
    next_interval = (df["timestamp"] - df["timestamp"].shift()) == pd.Timedelta(
        minutes=INTERVAL_MINUTES
    )
    continues = zero & zero.shift(fill_value=False) & same_series & next_interval
    run_id = (~continues).cumsum()
    run_length = zero.groupby(run_id).transform("sum")
    return zero & (run_length >= ZERO_RUN_MIN)


def clean_counts(
    raw: pd.DataFrame, ring_lonlat: Sequence[tuple[float, float]], buffer_m: float
) -> tuple[pd.DataFrame, CleaningReport]:
    """Apply the rules of the module docstring. Returns the cleaned rows and the report."""
    report = CleaningReport(rows_in=len(raw))
    log.info("raw rows: %d", len(raw))

    values = _parse_values(raw)
    valid = _valid(values)
    report.drop("missing_or_invalid", int((~valid).sum()))
    values = values[valid]

    ring_ft = _to_state_plane(ring_lonlat)
    buffer_ft = buffer_m * FT_PER_M
    inside = pd.Series(
        [in_region(x, y, ring_ft, buffer_ft) for x, y in zip(values["xFt"], values["yFt"], strict=True)],
        index=values.index,
        dtype=bool,
    )
    report.drop("outside_region", int((~inside).sum()))
    values = values[inside]

    df = pd.DataFrame(
        {
            "segmentId": values["segmentid"].astype("int64"),
            "direction": values["direction"],
            "timestamp": values["timestamp"],
            "volume": values["vol"].astype("int64"),
            "street": values["street"],
            "xFt": values["xFt"],
            "yFt": values["yFt"],
        }
    )
    duplicate = df.duplicated(["segmentId", "direction", "timestamp"], keep="first")
    report.drop("duplicate", int(duplicate.sum()))
    df = df[~duplicate]

    df = df.sort_values(["segmentId", "direction", "timestamp"], kind="stable").reset_index(drop=True)
    zero_run = _zero_run_rows(df)
    report.drop("zero_run", int(zero_run.sum()))
    df = df[~zero_run].reset_index(drop=True)

    df.insert(2, "date", df["timestamp"].dt.strftime("%Y-%m-%d"))
    df.insert(3, "hour", df["timestamp"].dt.hour.astype("int64"))
    df.insert(4, "minute", df["timestamp"].dt.minute.astype("int64"))
    df = df.drop(columns="timestamp")[list(CLEAN_COLUMNS)]

    _summarise(report, df)
    return df, report


def _summarise(report: CleaningReport, df: pd.DataFrame) -> None:
    report.rows_out = len(df)
    report.partial_days = 0
    report.date_min = report.date_max = None
    if len(df):
        per_day = df.groupby(["segmentId", "direction", "date"]).size()
        report.partial_days = int((per_day < INTERVALS_PER_DAY).sum())
        report.date_min, report.date_max = str(df["date"].min()), str(df["date"].max())
    log.info(
        "clean rows: %d (partial point-direction-days: %d)", report.rows_out, report.partial_days
    )


# --------------------------------------------------------------------------- edge matching

_QUADRANTS = ("NB", "EB", "SB", "WB")  # 0, 90, 180, 270 degrees on the grid


def load_network(path: Path) -> sumolib.net.Net:
    """Read base.net.xml without internal (junction) edges."""
    return sumolib.net.readNet(str(path))


def edge_bearing(edge: sumolib.net.edge.Edge) -> float:
    """Compass bearing (0 = north, clockwise) from the edge's first to its last shape point."""
    (x1, y1), (x2, y2) = edge.getShape()[0], edge.getShape()[-1]
    return math.degrees(math.atan2(x2 - x1, y2 - y1)) % 360


def grid_direction(bearing: float) -> str:
    """NB/EB/SB/WB of a bearing, measured on the Manhattan grid."""
    turned = (bearing - GRID_ANGLE_DEG) % 360
    return _QUADRANTS[int(((turned + 45) % 360) // 90)]


def match_edge(
    net: sumolib.net.Net,
    x_ft: float,
    y_ft: float,
    direction: str,
    *,
    max_distance_m: float = MAX_MATCH_DISTANCE_M,
) -> tuple[sumolib.net.edge.Edge | None, float | None]:
    """Nearest edge of the given direction within max_distance_m, and its distance in metres."""
    to_lonlat = Transformer.from_crs(STATE_PLANE_CRS, "EPSG:4326", always_xy=True)
    lon, lat = to_lonlat.transform(x_ft, y_ft)
    x, y = net.convertLonLat2XY(lon, lat)
    with warnings.catch_warnings():
        # Without the optional rtree package sumolib searches all edges; fine for 101 edges.
        warnings.filterwarnings("ignore", message="Module 'rtree' not available")
        candidates = net.getNeighboringEdges(x, y, max_distance_m, includeJunctions=False)
    fitting = [
        (distance, edge.getID(), edge)
        for edge, distance in candidates
        if edge.getFunction() != "internal" and grid_direction(edge_bearing(edge)) == direction
    ]
    if not fitting:
        return None, None
    distance, _, edge = min(fitting, key=lambda item: (item[0], item[1]))  # id breaks ties
    return edge, distance


def assign_edges(
    clean: pd.DataFrame,
    net: sumolib.net.Net,
    report: CleaningReport,
    *,
    max_distance_m: float = MAX_MATCH_DISTANCE_M,
) -> pd.DataFrame:
    """Add edgeId to every row of clean_counts(), then apply the unmatched and over_capacity rules."""
    keys = ["segmentId", "direction", "xFt", "yFt"]
    points = clean[[*keys, "street"]].drop_duplicates(keys).sort_values(keys)
    matched_rows = []
    report.matches = []
    for point in points.itertuples(index=False):
        edge, distance = match_edge(
            net, point.xFt, point.yFt, point.direction, max_distance_m=max_distance_m
        )
        matched_rows.append(
            {
                "segmentId": point.segmentId,
                "direction": point.direction,
                "xFt": point.xFt,
                "yFt": point.yFt,
                "edgeId": edge.getID() if edge else None,
                "matchDistanceM": round(distance, 1) if distance is not None else None,
                "lanes": edge.getLaneNumber() if edge else None,
            }
        )
        entry = {
            "segmentId": int(point.segmentId),
            "direction": point.direction,
            "street": point.street,
            "edgeId": edge.getID() if edge else None,
            "edgeName": edge.getName() if edge else None,
            "distanceM": round(distance, 1) if distance is not None else None,
        }
        same = (entry["segmentId"], entry["direction"], entry["edgeId"])
        if all((m["segmentId"], m["direction"], m["edgeId"]) != same for m in report.matches):
            report.matches.append(entry)

    matched = pd.DataFrame(
        matched_rows, columns=[*keys, "edgeId", "matchDistanceM", "lanes"]
    )
    df = clean.merge(matched, on=keys, how="left", validate="many_to_one")

    unmatched = df["edgeId"].isna()
    report.drop("unmatched", int(unmatched.sum()))
    df = df[~unmatched]

    limit = df["lanes"] * LANE_CAPACITY_VEH_H * INTERVAL_MINUTES / 60
    over = df["volume"] > limit
    report.drop("over_capacity", int(over.sum()))
    df = df[~over]

    df = df.sort_values(
        ["segmentId", "direction", "date", "hour", "minute"], kind="stable"
    ).reset_index(drop=True)
    df = df[list(OUTPUT_COLUMNS)].astype({"edgeId": str, "matchDistanceM": float})
    _summarise(report, df)
    return df


# --------------------------------------------------------------------------- output files

CLEAN_FILENAME = "counts_clean.csv"
META_FILENAME = "counts_clean.meta.json"
META_SCHEMA_VERSION = 1
SOURCE_TERMS_URL = "https://www.nyc.gov/home/terms-of-use.page"


def _data_relative(path: Path, layout: DataLayout) -> str:
    """Path inside the data root as 'demand/...'; only the file name for a path outside it."""
    try:
        return path.resolve().relative_to(layout.root.resolve()).as_posix()
    except ValueError:
        return path.name


def counts_to_csv(df: pd.DataFrame) -> str:
    """counts_clean.csv text: header plus rows, LF line endings on every OS."""
    return df.to_csv(index=False, lineterminator="\n")


def build_meta(
    report: CleaningReport,
    *,
    source_file: str,
    source_sha256: str,
    base_network_sha256: str,
    buffer_m: float,
    max_distance_m: float,
    generated_at: datetime,
) -> dict[str, Any]:
    """Content of counts_clean.meta.json (TH6): where the rows came from and why rows are gone."""
    return {
        "schemaVersion": META_SCHEMA_VERSION,
        "generatedAt": generated_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "output": {"file": f"demand/{CLEAN_FILENAME}", "columns": list(OUTPUT_COLUMNS)},
        "source": {
            "dataset": SOURCE_DATASET,
            "url": SOURCE_URL,
            "terms": SOURCE_TERMS_URL,
            "file": source_file,
            "sha256": source_sha256,
            "downloadedWith": "scripts/scrum8_explore.py",
        },
        "baseNetwork": {"file": f"base_network/{BASE_NETWORK_FILE}", "sha256": base_network_sha256},
        "settings": {
            "regionBufferM": buffer_m,
            "maxMatchDistanceM": max_distance_m,
            "gridAngleDeg": GRID_ANGLE_DEG,
            "laneCapacityVehH": LANE_CAPACITY_VEH_H,
            "intervalMinutes": INTERVAL_MINUTES,
            "zeroRunMin": ZERO_RUN_MIN,
        },
        "rowsIn": report.rows_in,
        "rowsOut": report.rows_out,
        "dateRange": {"from": report.date_min, "to": report.date_max},
        "partialDays": report.partial_days,
        "rules": [
            {"rule": r.rule, "description": r.description, "droppedRows": r.dropped}
            for r in report.rules
        ],
        "matches": report.matches,
    }


def prepare_counts(
    layout: DataLayout,
    region_config_path: Path,
    *,
    source: Path | None = None,
    max_distance_m: float = MAX_MATCH_DISTANCE_M,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Read, clean and match the raw counts; write counts_clean.csv and its meta file.

    Both files are derived data and are written again on every run; the raw
    file is only read. Returns the meta content.
    """
    source = source or layout.demand_dir() / "sources" / RAW_FILENAME
    if not source.is_file():
        raise FileNotFoundError(
            f"Raw traffic counts not found: {_data_relative(source, layout)} "
            "(download them with scripts/scrum8_explore.py)"
        )
    # Checks base.net.xml against manifest.json before anything is read (TH3).
    _, base_sha256 = _read_verified_base_network(layout)
    region = load_region_config(region_config_path)

    clean, report = clean_counts(read_raw_counts(source), region_ring(region), region.buffer_m)
    net = load_network(layout.base_network_dir() / BASE_NETWORK_FILE)
    counts = assign_edges(clean, net, report, max_distance_m=max_distance_m)

    meta = build_meta(
        report,
        source_file=_data_relative(source, layout),
        source_sha256=sha256_of(source),
        base_network_sha256=base_sha256,
        buffer_m=region.buffer_m,
        max_distance_m=max_distance_m,
        generated_at=now or datetime.now(UTC),
    )
    out_dir = layout.demand_dir()
    atomic_write_text(out_dir / CLEAN_FILENAME, counts_to_csv(counts))
    atomic_write_json(out_dir / META_FILENAME, meta)
    log.info("wrote demand/%s (%d rows) and demand/%s", CLEAN_FILENAME, len(counts), META_FILENAME)
    return meta

"""Parser for SUMO edge data output (edgedata-output.xml).

SUMO writes one ``<edge>`` row per edge for every ``<interval>`` (300 s in
Auris, see config/sumo/edgedata.add.xml). This module reads that file and
returns the values per edge, in interval order. The format is described in
docs/data-layout.md §3.6.

- The file is read as a stream (``iterparse``) through ``defusedxml``. Any
  ``<!DOCTYPE>``, entity declaration or external reference is refused.
- A missing attribute means "no data" and becomes ``None``, never 0. SUMO
  leaves values out for edges without vehicles, and ``traveltime`` also for
  jammed edges.
- Speeds are converted from m/s (SUMO) to km/h (domain unit) here.
- Internal edges (ids starting with ``:``) are kept apart from normal edges.
- A missing, empty, truncated or malformed file raises ``OutputParseError``.
  The result is returned only after the whole file was read, so a broken file
  never gives a partial result.
- This module only reads. Callers build the path with
  ``DataLayout.job_dir(job_id) / EDGEDATA_OUTPUT_FILE``.
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import iterparse

from auris.domain.network import ms_to_kmh

EDGEDATA_OUTPUT_FILE = "edgedata-output.xml"

INTERNAL_EDGE_PREFIX = ":"

_ROOT_TAG = "meandata"
_INTERVAL_TAG = "interval"
_EDGE_TAG = "edge"

# Nesting depth of each element: <meandata> 1, <interval> 2, <edge> 3.
_INTERVAL_DEPTH = 2
_EDGE_DEPTH = 3


class OutputParseError(ValueError):
    """The SUMO output file is missing, truncated or not in the expected format."""


@dataclass(frozen=True, slots=True)
class Interval:
    """One aggregation interval, in seconds since midnight of the simulated day."""

    begin_s: float
    end_s: float


@dataclass(frozen=True, slots=True)
class EdgeMeasurement:
    """Values of one edge in one interval. ``None`` means SUMO wrote no value.

    Units: densities vehicles/km (``lane_density`` per lane), ``occupancy`` %,
    ``speed_kmh`` km/h, ``speed_relative`` speed / speed limit, ``traveltime_s``
    mean seconds, ``waiting_time_s`` and ``time_loss_s`` seconds summed over
    vehicles, ``sampled_seconds`` vehicle-seconds, ``flow`` vehicles/hour,
    counts are vehicles.
    """

    interval: Interval
    sampled_seconds: float | None = None
    density: float | None = None
    lane_density: float | None = None
    occupancy: float | None = None
    speed_kmh: float | None = None
    speed_relative: float | None = None
    traveltime_s: float | None = None
    waiting_time_s: float | None = None
    time_loss_s: float | None = None
    flow: float | None = None
    departed: int | None = None
    arrived: int | None = None
    entered: int | None = None
    left: int | None = None


@dataclass(frozen=True, slots=True)
class EdgeDataOutput:
    """Parsed edge data of one run.

    ``edges`` and ``internal_edges`` map an edge id to its measurements in
    interval order. An edge has no entry for an interval SUMO did not write
    it in.
    """

    intervals: tuple[Interval, ...]
    edges: dict[str, tuple[EdgeMeasurement, ...]]
    internal_edges: dict[str, tuple[EdgeMeasurement, ...]]


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"not a finite number: {value!r}")
    return number


def _speed_kmh(value: str) -> float:
    return ms_to_kmh(_finite_float(value))


# SUMO attribute -> (EdgeMeasurement field, converter). Other attributes are ignored.
_EDGE_FIELDS: dict[str, tuple[str, Callable[[str], float | int]]] = {
    "sampledSeconds": ("sampled_seconds", _finite_float),
    "density": ("density", _finite_float),
    "laneDensity": ("lane_density", _finite_float),
    "occupancy": ("occupancy", _finite_float),
    "speed": ("speed_kmh", _speed_kmh),
    "speedRelative": ("speed_relative", _finite_float),
    "traveltime": ("traveltime_s", _finite_float),
    "waitingTime": ("waiting_time_s", _finite_float),
    "timeLoss": ("time_loss_s", _finite_float),
    "flow": ("flow", _finite_float),
    "departed": ("departed", int),
    "arrived": ("arrived", int),
    "entered": ("entered", int),
    "left": ("left", int),
}


def parse_edgedata(path: Path | str) -> EdgeDataOutput:
    """Read a SUMO edge data file. Raises ``OutputParseError`` on any problem."""
    path = Path(path)
    try:
        with path.open("rb") as source:
            return _parse(source, path.name)
    except OutputParseError:
        raise
    except OSError as exc:
        raise OutputParseError(f"{path.name}: cannot read file ({type(exc).__name__})") from exc
    except DefusedXmlException as exc:
        raise OutputParseError(f"{path.name}: forbidden XML construct ({type(exc).__name__})") from exc
    except ET.ParseError as exc:
        line, column = exc.position
        raise OutputParseError(
            f"{path.name}: malformed or truncated XML at line {line}, column {column}"
        ) from exc


def _parse(source, name: str) -> EdgeDataOutput:
    intervals: list[Interval] = []
    edges: dict[str, list[EdgeMeasurement]] = {}
    internal_edges: dict[str, list[EdgeMeasurement]] = {}
    root: ET.Element | None = None
    current: Interval | None = None
    seen_in_interval: set[str] = set()
    depth = 0

    events = iterparse(source, events=("start", "end"), forbid_dtd=True)
    for event, elem in events:
        if event == "start":
            depth += 1
            if depth == 1:
                if elem.tag != _ROOT_TAG:
                    raise OutputParseError(
                        f"{name}: root element is <{elem.tag}>, expected <{_ROOT_TAG}>"
                    )
                root = elem
            elif elem.tag == _INTERVAL_TAG:
                if depth != _INTERVAL_DEPTH:
                    raise OutputParseError(f"{name}: <{_INTERVAL_TAG}> outside <{_ROOT_TAG}>")
                current = _read_interval(elem, name)
                intervals.append(current)
                seen_in_interval = set()
            elif elem.tag == _EDGE_TAG and (depth != _EDGE_DEPTH or current is None):
                raise OutputParseError(f"{name}: <{_EDGE_TAG}> outside <{_INTERVAL_TAG}>")
            continue

        depth -= 1
        if elem.tag == _EDGE_TAG and depth == _EDGE_DEPTH - 1:
            edge_id, measurement = _read_edge(elem, current, name)
            if edge_id in seen_in_interval:
                raise OutputParseError(
                    f"{name}: edge {edge_id!r} appears twice in interval "
                    f"{current.begin_s}-{current.end_s}"
                )
            seen_in_interval.add(edge_id)
            target = internal_edges if edge_id.startswith(INTERNAL_EDGE_PREFIX) else edges
            target.setdefault(edge_id, []).append(measurement)
            elem.clear()
        elif elem.tag == _INTERVAL_TAG and depth == _INTERVAL_DEPTH - 1:
            current = None
            if root is not None:
                root.clear()  # drop the finished interval to keep memory flat

    if not intervals:
        raise OutputParseError(f"{name}: no <{_INTERVAL_TAG}> element")
    return EdgeDataOutput(
        intervals=tuple(intervals),
        edges={edge_id: tuple(rows) for edge_id, rows in edges.items()},
        internal_edges={edge_id: tuple(rows) for edge_id, rows in internal_edges.items()},
    )


def _read_interval(elem: ET.Element, name: str) -> Interval:
    begin = _required_number(elem, "begin", name)
    end = _required_number(elem, "end", name)
    if end <= begin:
        raise OutputParseError(f"{name}: interval end {end} is not after begin {begin}")
    return Interval(begin_s=begin, end_s=end)


def _required_number(elem: ET.Element, attribute: str, name: str) -> float:
    value = elem.get(attribute)
    if value is None:
        raise OutputParseError(f"{name}: <{elem.tag}> without {attribute!r}")
    try:
        return _finite_float(value)
    except ValueError as exc:
        raise OutputParseError(f"{name}: <{elem.tag}> {attribute}={value!r} is not a number") from exc


def _read_edge(
    elem: ET.Element, interval: Interval, name: str
) -> tuple[str, EdgeMeasurement]:
    edge_id = elem.get("id")
    if not edge_id:
        raise OutputParseError(f"{name}: <{_EDGE_TAG}> without 'id'")
    values: dict[str, float | int] = {}
    for attribute, (field, convert) in _EDGE_FIELDS.items():
        raw = elem.get(attribute)
        if raw is None:
            continue
        try:
            values[field] = convert(raw)
        except ValueError as exc:
            raise OutputParseError(
                f"{name}: edge {edge_id!r} {attribute}={raw!r} is not a valid number"
            ) from exc
    return edge_id, EdgeMeasurement(interval=interval, **values)

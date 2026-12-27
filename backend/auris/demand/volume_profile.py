"""Hourly volume profiles of the cleaned traffic counts (HLD AS4, TH6; R2, R7, R11).

Input: `demand/counts_clean.csv` (see `auris.demand.cleaning`). One row is the
number of vehicles that passed one count point in one direction during one
15-minute interval, already matched to a `base.net.xml` edge.

For every edge and every hour (0-23, local NYC time) the profile gives the mean
volume in vehicles per hour. It is computed from 15-minute slots, so no
measurement is thrown away:

1. For each edge, hour and slot (minute 0, 15, 30, 45) take the mean of all
   measurements of that slot: every day and every count point of the edge.
   Count points on the same edge and direction see the same vehicles, so they
   are averaged, never added up.
2. The hourly volume is the sum of the 4 slot means. The mean of hourly totals
   equals the sum of the slot means, and a slot that is missing on one day is
   covered by the same slot on other days, which keeps the trend inside the
   hour (the morning peak rises from 07:00 to 07:45).
3. A slot without any measurement gets the mean of the other slot means of
   that hour, and the hour is flagged ``estimated``.
4. An hour without any measurement is ``None``.

Profiles are built for all days, weekdays (Monday-Friday) and weekends
(Saturday, Sunday). Public holidays are not separated.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import pandas as pd

from auris.demand.cleaning import CLEAN_FILENAME, META_FILENAME, OUTPUT_COLUMNS
from auris.network.bootstrap import sha256_of
from auris.storage.atomic import atomic_write_json
from auris.storage.layout import DataLayout

log = logging.getLogger("auris.demand.volume_profile")

PROFILE_FILENAME = "volume_profile.json"
SCHEMA_VERSION = 1
PEAK_TOP = 5

HOURS = 24
SLOT_MINUTES = (0, 15, 30, 45)
DAY_TYPES = ("all", "weekday", "weekend")
DEFAULT_RANGE = (7, 9)  # morning peak 07:00-09:00 (R7)
VOLUME_DECIMALS = 1

METHOD_DESCRIPTION = (
    "Hourly volume = sum of the 4 slot means (15 min); a slot mean is the mean of all "
    "measurements of the edge in that slot (all days, all count points; points on one "
    "edge are averaged). A slot without data gets the mean of the other slots of that "
    "hour (estimated=true). An hour without data is null."
)


def _day_type_subsets(counts: pd.DataFrame) -> dict[str, pd.DataFrame]:
    weekend = pd.to_datetime(counts["date"], format="%Y-%m-%d").dt.day_of_week >= 5
    return {"all": counts, "weekday": counts[~weekend], "weekend": counts[weekend]}


def _empty_profile() -> dict[str, list[Any]]:
    return {"volume": [None] * HOURS, "sampleDays": [0] * HOURS, "estimated": [False] * HOURS}


def _profiles_of(counts: pd.DataFrame) -> dict[str, dict[str, list[Any]]]:
    """Profile of one day type for every edge that has rows in `counts`."""
    profiles: dict[str, dict[str, list[Any]]] = {}
    if counts.empty:
        return profiles
    slot_means = counts.groupby(["edgeId", "hour", "minute"])["volume"].mean()
    sample_days = counts.drop_duplicates(
        ["edgeId", "segmentId", "direction", "date", "hour"]
    ).groupby(["edgeId", "hour"]).size()

    for (edge_id, hour), slots in slot_means.groupby(level=["edgeId", "hour"]):
        profile = profiles.setdefault(str(edge_id), _empty_profile())
        means = slots.to_numpy(dtype=float)
        complete = len(means) == len(SLOT_MINUTES)
        volume = means.sum() if complete else means.mean() * len(SLOT_MINUTES)
        profile["volume"][hour] = round(float(volume), VOLUME_DECIMALS)
        profile["estimated"][hour] = not complete
        profile["sampleDays"][hour] = int(sample_days[(edge_id, hour)])
    return profiles


def compute_profiles(counts: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Edge id -> its count points and its profile per day type (see the module docstring).

    `counts` has the columns of `counts_clean.csv`. Edges are sorted by id and
    every edge has all day types; a day type without rows has only null hours.
    """
    by_type = {name: _profiles_of(subset) for name, subset in _day_type_subsets(counts).items()}
    edges: dict[str, dict[str, Any]] = {}
    for edge_id in sorted(by_type["all"]):
        rows = counts[counts["edgeId"] == edge_id]
        points = rows[["segmentId", "direction"]].drop_duplicates().sort_values(
            ["segmentId", "direction"]
        )
        edges[edge_id] = {
            "points": [
                {"segmentId": int(p.segmentId), "direction": p.direction}
                for p in points.itertuples(index=False)
            ],
            "profiles": {
                name: by_type[name].get(edge_id, _empty_profile()) for name in DAY_TYPES
            },
        }
    return edges


def _check_range(start: int, end: int) -> None:
    if not (0 <= start < end <= HOURS):
        raise ValueError(f"hour range must satisfy 0 <= start < end <= {HOURS}, got {start}-{end}")


def _check_day_type(day_type: str) -> None:
    if day_type not in DAY_TYPES:
        raise ValueError(f"day_type must be one of {DAY_TYPES}, got {day_type!r}")


class VolumeProfile:
    """Read access to the edge profiles of `volume_profile.json`."""

    def __init__(self, edges: Mapping[str, Mapping[str, Any]]) -> None:
        self._edges = edges

    def edge_ids(self) -> list[str]:
        return sorted(self._edges)

    def hourly(self, edge_id: str, day_type: str = "all") -> list[float | None] | None:
        """The 24 hourly volumes of an edge, or None when the edge has no counts."""
        _check_day_type(day_type)
        edge = self._edges.get(edge_id)
        return None if edge is None else list(edge["profiles"][day_type]["volume"])

    def _range(
        self, edge_id: str, start: int, end: int, day_type: str
    ) -> dict[str, list[Any]] | None:
        _check_range(start, end)
        _check_day_type(day_type)
        edge = self._edges.get(edge_id)
        if edge is None:
            return None
        profile = edge["profiles"][day_type]
        return {key: list(profile[key][start:end]) for key in ("volume", "sampleDays", "estimated")}

    def volume_for_range(
        self,
        edge_id: str,
        start: int = DEFAULT_RANGE[0],
        end: int = DEFAULT_RANGE[1],
        day_type: str = "all",
        *,
        allow_estimated: bool = True,
    ) -> float | None:
        """Total volume of the hours start..end-1 (7, 9 = 07:00-09:00).

        None when the edge has no counts or one of the hours has no value:
        "not measured" must never look like "no vehicles". With
        allow_estimated=False an hour with a filled-in slot also gives None.
        """
        hours = self._range(edge_id, start, end, day_type)
        if hours is None or any(v is None for v in hours["volume"]):
            return None
        if not allow_estimated and any(hours["estimated"]):
            return None
        return round(sum(hours["volume"]), VOLUME_DECIMALS)

    def peak_edges(
        self,
        start: int = DEFAULT_RANGE[0],
        end: int = DEFAULT_RANGE[1],
        top: int = 5,
        day_type: str = "all",
        *,
        allow_estimated: bool = True,
    ) -> list[dict[str, Any]]:
        """The `top` edges with the highest range volume; ties are broken by edge id.

        Each entry says whether an hour of the range is estimated and the
        smallest number of point-days behind an hour, so a weak value is visible.
        """
        entries = []
        for edge_id in self.edge_ids():
            volume = self.volume_for_range(
                edge_id, start, end, day_type, allow_estimated=allow_estimated
            )
            if volume is None:
                continue
            hours = self._range(edge_id, start, end, day_type)
            assert hours is not None
            entries.append(
                {
                    "edgeId": edge_id,
                    "volume": volume,
                    "estimated": any(hours["estimated"]),
                    "minSampleDays": min(hours["sampleDays"]),
                }
            )
        entries.sort(key=lambda item: (-item["volume"], item["edgeId"]))
        return entries[:top]


# --------------------------------------------------------------------------- files


class CountsSchemaError(ValueError):
    """counts_clean.csv or its meta file cannot be read as the cleaning step writes them."""


def read_clean_counts(layout: DataLayout) -> tuple[pd.DataFrame, dict[str, Any]]:
    """counts_clean.csv and counts_clean.meta.json; FileNotFoundError when one is missing."""
    csv_path = layout.demand_dir() / CLEAN_FILENAME
    meta_path = layout.demand_dir() / META_FILENAME
    for path in (csv_path, meta_path):
        if not path.is_file():
            raise FileNotFoundError(
                f"Cleaned traffic counts not found: demand/{path.name} "
                "(create them with python -m auris.cli.prepare_demand)"
            )
    counts = pd.read_csv(csv_path, dtype={"edgeId": str, "direction": str, "date": str})
    missing = [c for c in OUTPUT_COLUMNS if c not in counts.columns]
    if missing:
        raise CountsSchemaError(f"demand/{CLEAN_FILENAME}: missing columns {missing}")
    try:
        clean_meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CountsSchemaError(f"demand/{META_FILENAME}: not valid JSON ({exc})") from exc
    return counts, clean_meta


def build_document(
    counts: pd.DataFrame,
    *,
    counts_sha256: str,
    clean_meta: Mapping[str, Any],
    generated_at: datetime,
) -> dict[str, Any]:
    """Content of volume_profile.json: meta (TH6) plus the edge profiles."""
    edges = compute_profiles(counts)
    profile = VolumeProfile(edges)
    start, end = DEFAULT_RANGE
    dates = counts["date"]
    return {
        "schemaVersion": SCHEMA_VERSION,
        "meta": {
            "generatedAt": generated_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": {
                "file": f"demand/{CLEAN_FILENAME}",
                "sha256": counts_sha256,
                "rows": len(counts),
                "dateRange": {
                    "from": str(dates.min()) if len(dates) else None,
                    "to": str(dates.max()) if len(dates) else None,
                },
                "cleanMeta": {
                    "file": f"demand/{META_FILENAME}",
                    "generatedAt": clean_meta.get("generatedAt"),
                    "rawSha256": clean_meta.get("source", {}).get("sha256"),
                    "baseNetworkSha256": clean_meta.get("baseNetwork", {}).get("sha256"),
                },
            },
            "method": METHOD_DESCRIPTION,
            "unit": "vehicles per hour",
            "hours": "0-23, local NYC time; hour h covers h:00 to h:59",
            "dayTypes": {
                "all": "every day",
                "weekday": "Monday to Friday",
                "weekend": "Saturday and Sunday (public holidays are not separated)",
            },
            "edgeCount": len(edges),
            "peakSummary": {
                "range": {"start": start, "end": end},
                "top": PEAK_TOP,
                "edges": {
                    day_type: profile.peak_edges(start, end, PEAK_TOP, day_type)
                    for day_type in DAY_TYPES
                },
            },
        },
        "edges": edges,
    }


def build_volume_profile(layout: DataLayout, *, now: datetime | None = None) -> dict[str, Any]:
    """Read the cleaned counts, write demand/volume_profile.json and return its content."""
    counts, clean_meta = read_clean_counts(layout)
    document = build_document(
        counts,
        counts_sha256=sha256_of(layout.demand_dir() / CLEAN_FILENAME),
        clean_meta=clean_meta,
        generated_at=now or datetime.now(UTC),
    )
    atomic_write_json(layout.demand_dir() / PROFILE_FILENAME, document)
    log.info(
        "wrote demand/%s (%d edges from %d rows)",
        PROFILE_FILENAME, document["meta"]["edgeCount"], len(counts),
    )
    return document


def load_volume_profile(layout: DataLayout) -> VolumeProfile:
    """VolumeProfile of demand/volume_profile.json; FileNotFoundError when it is missing."""
    path = layout.demand_dir() / PROFILE_FILENAME
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schemaVersion") != SCHEMA_VERSION:
        raise ValueError(
            f"demand/{PROFILE_FILENAME}: schemaVersion {document.get('schemaVersion')!r}, "
            f"expected {SCHEMA_VERSION}"
        )
    return VolumeProfile(document["edges"])

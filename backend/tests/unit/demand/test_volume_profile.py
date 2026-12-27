"""Hourly volume profiles: slot means, day types, range totals and peak edges."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pandas as pd
import pytest

from auris.demand import volume_profile
from auris.demand.cleaning import CLEAN_FILENAME, META_FILENAME, OUTPUT_COLUMNS, counts_to_csv
from auris.demand.volume_profile import (
    DAY_TYPES,
    PROFILE_FILENAME,
    CountsSchemaError,
    VolumeProfile,
    build_document,
    build_volume_profile,
    compute_profiles,
    load_volume_profile,
)
from auris.network.bootstrap import sha256_of
from auris.storage.layout import DataLayout

MONDAY, TUESDAY, FRIDAY, SATURDAY = "2019-12-16", "2019-12-17", "2019-12-20", "2019-12-21"


def _counts(*rows: tuple) -> pd.DataFrame:
    """Rows of (edgeId, segmentId, direction, date, hour, minute, volume)."""
    return pd.DataFrame([[*row, 10.0] for row in rows], columns=list(OUTPUT_COLUMNS))


def _hour(edge: str, segment: int, date: str, hour: int, volumes: list[int | None]) -> list[tuple]:
    """One row per 15-minute slot of an hour; None leaves the slot out."""
    return [
        (edge, segment, "NB", date, hour, minute, volume)
        for minute, volume in zip((0, 15, 30, 45), volumes, strict=True)
        if volume is not None
    ]


def _peak(edge: str, volume: float, estimated: bool = False, days: int = 1) -> dict:
    return {"edgeId": edge, "volume": volume, "estimated": estimated, "minSampleDays": days}


def _profile(edges: dict, edge: str = "e1", day_type: str = "all") -> dict:
    return edges[edge]["profiles"][day_type]


# --------------------------------------------------------------------------- compute_profiles


def test_full_hour_is_the_sum_of_its_four_slots() -> None:
    edges = compute_profiles(_counts(*_hour("e1", 1, MONDAY, 7, [100, 110, 120, 150])))
    profile = _profile(edges)
    assert profile["volume"][7] == 480.0
    assert profile["sampleDays"][7] == 1
    assert profile["estimated"][7] is False


def test_missing_slot_is_covered_by_the_same_slot_on_other_days() -> None:
    edges = compute_profiles(
        _counts(
            *_hour("e1", 1, MONDAY, 7, [100, 110, 120, None]),
            *_hour("e1", 1, TUESDAY, 7, [100, 110, 120, 150]),
        )
    )
    profile = _profile(edges)
    # 07:45 comes from Tuesday only; the in-hour mean would give 460.
    assert profile["volume"][7] == 480.0
    assert profile["sampleDays"][7] == 2
    assert profile["estimated"][7] is False


def test_slot_without_any_data_gets_the_mean_of_the_other_slots() -> None:
    edges = compute_profiles(_counts(*_hour("e1", 1, MONDAY, 7, [100, 120, None, None])))
    profile = _profile(edges)
    assert profile["volume"][7] == 440.0  # (100 + 120) / 2 * 4
    assert profile["estimated"][7] is True


def test_points_on_the_same_edge_are_averaged_not_added() -> None:
    edges = compute_profiles(
        _counts(
            *_hour("e1", 1, MONDAY, 7, [100, 100, 100, 100]),
            *_hour("e1", 2, MONDAY, 7, [200, 200, 200, 200]),
        )
    )
    assert _profile(edges)["volume"][7] == 600.0
    assert _profile(edges)["sampleDays"][7] == 2
    assert edges["e1"]["points"] == [
        {"segmentId": 1, "direction": "NB"},
        {"segmentId": 2, "direction": "NB"},
    ]


def test_weekday_and_weekend_profiles_are_separate() -> None:
    edges = compute_profiles(
        _counts(
            *_hour("e1", 1, FRIDAY, 7, [100, 100, 100, 100]),
            *_hour("e1", 1, SATURDAY, 7, [50, 50, 50, 50]),
        )
    )
    assert _profile(edges, day_type="weekday")["volume"][7] == 400.0
    assert _profile(edges, day_type="weekend")["volume"][7] == 200.0
    assert _profile(edges, day_type="all")["volume"][7] == 300.0


def test_hour_without_data_is_none() -> None:
    edges = compute_profiles(_counts(*_hour("e1", 1, MONDAY, 7, [100, 100, 100, 100])))
    profile = _profile(edges)
    assert len(profile["volume"]) == 24
    assert profile["volume"][8] is None
    assert profile["sampleDays"][8] == 0
    assert profile["estimated"][8] is False


def test_day_type_without_rows_has_only_null_hours() -> None:
    edges = compute_profiles(_counts(*_hour("e1", 1, MONDAY, 7, [100, 100, 100, 100])))
    assert set(edges["e1"]["profiles"]) == set(DAY_TYPES)
    assert _profile(edges, day_type="weekend")["volume"] == [None] * 24


def test_edges_are_sorted_by_id() -> None:
    edges = compute_profiles(
        _counts(
            *_hour("e2", 2, MONDAY, 7, [1, 1, 1, 1]),
            *_hour("e1", 1, MONDAY, 7, [1, 1, 1, 1]),
        )
    )
    assert list(edges) == ["e1", "e2"]


def test_empty_counts_give_no_edges() -> None:
    assert compute_profiles(_counts()) == {}


# --------------------------------------------------------------------------- VolumeProfile


@pytest.fixture
def profile() -> VolumeProfile:
    return VolumeProfile(
        compute_profiles(
            _counts(
                *_hour("e1", 1, MONDAY, 7, [100, 100, 100, 100]),
                *_hour("e1", 1, MONDAY, 8, [120, 120, 120, 120]),
                *_hour("e1", 1, MONDAY, 9, [999, 999, 999, 999]),
                *_hour("e2", 2, MONDAY, 7, [300, 300, 300, 300]),
            )
        )
    )


def test_range_is_half_open_and_defaults_to_the_morning_peak(profile: VolumeProfile) -> None:
    assert profile.volume_for_range("e1", 7, 9) == 880.0  # 400 + 480, 09:00 not included
    assert profile.volume_for_range("e1") == 880.0
    assert profile.volume_for_range("e1", 7, 8) == 400.0


def test_unknown_edge_gives_none(profile: VolumeProfile) -> None:
    assert profile.volume_for_range("not-counted") is None
    assert profile.hourly("not-counted") is None


def test_range_with_a_missing_hour_gives_none(profile: VolumeProfile) -> None:
    assert profile.volume_for_range("e2", 7, 9) is None  # 08:00 has no counts


@pytest.mark.parametrize(("start", "end"), [(9, 7), (7, 7), (-1, 3), (0, 25)])
def test_invalid_range_is_rejected(profile: VolumeProfile, start: int, end: int) -> None:
    with pytest.raises(ValueError, match="hour range"):
        profile.volume_for_range("e1", start, end)


def test_unknown_day_type_is_rejected(profile: VolumeProfile) -> None:
    with pytest.raises(ValueError, match="day_type"):
        profile.volume_for_range("e1", day_type="holiday")


def test_peak_edges_skip_edges_without_a_full_range(profile: VolumeProfile) -> None:
    assert profile.peak_edges(7, 9) == [_peak("e1", 880.0)]
    assert profile.peak_edges(7, 8) == [
        _peak("e2", 1200.0),
        _peak("e1", 400.0),
    ]


def test_peak_edges_keep_the_top_n_and_break_ties_by_id() -> None:
    profile = VolumeProfile(
        compute_profiles(
            _counts(
                *_hour("b", 1, MONDAY, 7, [10, 10, 10, 10]),
                *_hour("a", 2, MONDAY, 7, [10, 10, 10, 10]),
                *_hour("c", 3, MONDAY, 7, [5, 5, 5, 5]),
            )
        )
    )
    assert profile.peak_edges(7, 8, top=2) == [
        _peak("a", 40.0),
        _peak("b", 40.0),
    ]


# --------------------------------------------------------------------------- files

NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
CLEAN_META = {
    "generatedAt": "2026-12-24T10:00:00Z",
    "source": {"sha256": "a" * 64},
    "baseNetwork": {"sha256": "b" * 64},
}


def _write_inputs(layout: DataLayout, counts: pd.DataFrame, meta: dict | None = None) -> None:
    demand = layout.demand_dir()
    demand.mkdir(parents=True, exist_ok=True)
    (demand / CLEAN_FILENAME).write_text(counts_to_csv(counts), encoding="utf-8")
    (demand / META_FILENAME).write_text(json.dumps(meta or CLEAN_META), encoding="utf-8")


def _sample_counts() -> pd.DataFrame:
    return _counts(
        *_hour("1537171332#0", 139555, MONDAY, 7, [100, 100, 100, 100]),
        *_hour("1537171332#0", 139555, MONDAY, 8, [120, 120, 120, 120]),
        *_hour("458180187#0", 35973, SATURDAY, 7, [50, 50, 50, None]),
    )


def _forbid_nan(value: str) -> None:
    raise AssertionError(f"{value} in JSON")


def test_document_meta_records_source_method_and_peak_summary() -> None:
    document = build_document(
        _sample_counts(), counts_sha256="c" * 64, clean_meta=CLEAN_META, generated_at=NOW
    )
    meta = document["meta"]
    assert document["schemaVersion"] == 1
    assert meta["generatedAt"] == "2026-12-27T12:00:00Z"
    assert meta["source"] == {
        "file": "demand/counts_clean.csv",
        "sha256": "c" * 64,
        "rows": 11,
        "dateRange": {"from": MONDAY, "to": SATURDAY},
        "cleanMeta": {
            "file": "demand/counts_clean.meta.json",
            "generatedAt": "2026-12-24T10:00:00Z",
            "rawSha256": "a" * 64,
            "baseNetworkSha256": "b" * 64,
        },
    }
    assert meta["unit"] == "vehicles per hour"
    assert "slot means" in meta["method"]
    assert meta["edgeCount"] == 2
    assert meta["peakSummary"]["range"] == {"start": 7, "end": 9}
    assert meta["peakSummary"]["edges"]["all"] == [_peak("1537171332#0", 880.0)]
    assert meta["peakSummary"]["edges"]["weekend"] == []


def test_build_writes_the_profile_with_atomic_write_json(tmp_path, monkeypatch) -> None:
    layout = DataLayout(tmp_path)
    _write_inputs(layout, _sample_counts())
    written: list = []
    monkeypatch.setattr(
        volume_profile, "atomic_write_json", lambda path, obj: written.append((path, obj))
    )
    document = build_volume_profile(layout, now=NOW)
    assert written == [(layout.demand_dir() / PROFILE_FILENAME, document)]


def test_build_writes_json_without_nan_that_loads_back(tmp_path) -> None:
    layout = DataLayout(tmp_path)
    _write_inputs(layout, _sample_counts())
    build_volume_profile(layout, now=NOW)

    text = (layout.demand_dir() / PROFILE_FILENAME).read_text(encoding="utf-8")
    document = json.loads(text, parse_constant=_forbid_nan)
    assert document["meta"]["source"]["sha256"] == sha256_of(layout.demand_dir() / CLEAN_FILENAME)
    assert document["edges"]["458180187#0"]["profiles"]["all"]["volume"][7] == 200.0
    assert document["edges"]["458180187#0"]["profiles"]["all"]["estimated"][7] is True

    profile = load_volume_profile(layout)
    assert profile.edge_ids() == ["1537171332#0", "458180187#0"]
    assert profile.volume_for_range("1537171332#0") == 880.0
    assert profile.volume_for_range("458180187#0", 7, 8, day_type="weekend") == 200.0


def test_build_reads_edge_ids_as_text(tmp_path) -> None:
    layout = DataLayout(tmp_path)
    _write_inputs(layout, _counts(*_hour("12345", 1, MONDAY, 7, [1, 1, 1, 1])))
    document = build_volume_profile(layout, now=NOW)
    assert list(document["edges"]) == ["12345"]


@pytest.mark.parametrize("missing", [CLEAN_FILENAME, META_FILENAME])
def test_missing_input_raises_and_writes_nothing(tmp_path, missing: str) -> None:
    layout = DataLayout(tmp_path)
    _write_inputs(layout, _sample_counts())
    (layout.demand_dir() / missing).unlink()
    with pytest.raises(FileNotFoundError, match=missing):
        build_volume_profile(layout, now=NOW)
    assert not (layout.demand_dir() / PROFILE_FILENAME).exists()


def test_counts_without_the_expected_columns_are_rejected(tmp_path) -> None:
    layout = DataLayout(tmp_path)
    _write_inputs(layout, _sample_counts().drop(columns="volume"))
    with pytest.raises(CountsSchemaError, match="volume"):
        build_volume_profile(layout, now=NOW)
    assert not (layout.demand_dir() / PROFILE_FILENAME).exists()


def test_meta_that_is_not_json_is_rejected(tmp_path) -> None:
    layout = DataLayout(tmp_path)
    _write_inputs(layout, _sample_counts())
    (layout.demand_dir() / META_FILENAME).write_text("{not json", encoding="utf-8")
    with pytest.raises(CountsSchemaError, match="not valid JSON"):
        build_volume_profile(layout, now=NOW)


def test_profile_with_another_schema_version_is_rejected(tmp_path) -> None:
    layout = DataLayout(tmp_path)
    layout.demand_dir().mkdir(parents=True)
    (layout.demand_dir() / PROFILE_FILENAME).write_text(
        json.dumps({"schemaVersion": 99, "edges": {}}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="schemaVersion 99"):
        load_volume_profile(layout)


# --------------------------------------------------------------------------- estimated hours


@pytest.fixture
def partly_estimated() -> VolumeProfile:
    return VolumeProfile(
        compute_profiles(
            _counts(
                *_hour("full", 1, MONDAY, 7, [100, 100, 100, 100]),
                *_hour("full", 1, MONDAY, 8, [100, 100, 100, 100]),
                *_hour("full", 1, TUESDAY, 8, [100, 100, 100, 100]),
                *_hour("guess", 2, MONDAY, 7, [300, 300, 300, 300]),
                *_hour("guess", 2, MONDAY, 8, [300, None, None, None]),
            )
        )
    )


def test_estimated_hours_count_unless_they_are_excluded(partly_estimated: VolumeProfile) -> None:
    assert partly_estimated.volume_for_range("guess") == 2400.0
    assert partly_estimated.volume_for_range("guess", allow_estimated=False) is None
    assert partly_estimated.volume_for_range("full", allow_estimated=False) == 800.0


def test_peak_entries_flag_estimated_ranges_and_their_sample_size(
    partly_estimated: VolumeProfile,
) -> None:
    assert partly_estimated.peak_edges() == [
        _peak("guess", 2400.0, estimated=True, days=1),
        _peak("full", 800.0, estimated=False, days=1),  # 07:00 has only Monday
    ]
    assert partly_estimated.peak_edges(allow_estimated=False) == [_peak("full", 800.0)]

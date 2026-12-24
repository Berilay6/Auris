"""SCRUM-28: reading, region filter and cleaning rules of auris.demand.cleaning."""

from __future__ import annotations

import logging
import math
from pathlib import Path

import pandas as pd
import pytest

from auris.demand import cleaning
from auris.demand.cleaning import (
    CLEAN_COLUMNS,
    RAW_COLUMNS,
    RawSchemaError,
    clean_counts,
    parse_point,
    read_raw_counts,
    region_ring,
)
from auris.network.bootstrap import load_region_config

TESTS_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = TESTS_DIR.parents[1]
FIXTURE = TESTS_DIR / "fixtures" / "atvc_counts.sample.csv"
PILOT_CONFIG = REPO_ROOT / "config" / "pilot_region.yaml"

REGION = load_region_config(PILOT_CONFIG)
RING = region_ring(REGION)
BUFFER_M = REGION.buffer_m

# A count point inside the pilot region (Lexington Ave, segment 35973).
LEX_POINT = "POINT (991756.2460812922 214618.41246538094)"


def _row(**overrides: object) -> dict[str, str]:
    row = {
        "requestid": "1", "boro": "Manhattan", "yr": "2019", "m": "12", "d": "20",
        "hh": "7", "mm": "0", "vol": "100", "segmentid": "35973", "wktgeom": LEX_POINT,
        "street": "LEXINGTON AVENUE", "fromst": "East 49 Street", "tost": "East 48 Street",
        "direction": "SB",
    }
    row.update({key: str(value) for key, value in overrides.items()})
    return row


def _series(volumes: list[int], *, start_hour: int = 0, **overrides: object) -> list[dict[str, str]]:
    """Consecutive 15-minute rows starting at start_hour:00."""
    rows = []
    for i, vol in enumerate(volumes):
        minutes = start_hour * 60 + i * 15
        rows.append(_row(hh=minutes // 60, mm=minutes % 60, vol=vol, **overrides))
    return rows


def _frame(rows: list[dict[str, str]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=list(RAW_COLUMNS), dtype=str)


def _dropped(report: cleaning.CleaningReport) -> dict[str, int]:
    return {result.rule: result.dropped for result in report.rules}


# --------------------------------------------------------------------------- reading


def test_read_raw_counts_reads_all_columns_as_text() -> None:
    raw = read_raw_counts(FIXTURE)
    assert len(raw) == 42
    assert set(RAW_COLUMNS) <= set(raw.columns)
    assert all(pd.api.types.is_string_dtype(dtype) for dtype in raw.dtypes)
    assert raw.loc[raw["vol"] == "", "vol"].size == 1  # empty stays "", not NaN


def test_read_raw_counts_rejects_a_file_without_the_dataset_columns(tmp_path: Path) -> None:
    path = tmp_path / "wrong.csv"
    path.write_text("segmentid,vol\n1,2\n", encoding="utf-8")
    with pytest.raises(RawSchemaError, match="missing columns"):
        read_raw_counts(path)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("POINT (991756.25 214618.41)", (991756.25, 214618.41)),
        ("point(1 2)", (1.0, 2.0)),
        ("POINT EMPTY", None),
        ("", None),
        ("LINESTRING (1 2, 3 4)", None),
    ],
)
def test_parse_point(text: str, expected: tuple[float, float] | None) -> None:
    assert parse_point(text) == expected


# --------------------------------------------------------------------------- fixture as a whole


def test_fixture_report_counts_every_rule() -> None:
    clean, report = clean_counts(read_raw_counts(FIXTURE), RING, BUFFER_M)
    assert report.rows_in == 42
    assert [r.rule for r in report.rules] == [
        "missing_or_invalid", "outside_region", "duplicate", "zero_run",
    ]
    assert _dropped(report) == {
        "missing_or_invalid": 7, "outside_region": 2, "duplicate": 1, "zero_run": 5,
    }
    assert report.rows_out == len(clean) == 42 - 7 - 2 - 1 - 5
    assert all(r.description for r in report.rules)
    assert (report.date_min, report.date_max) == ("2010-10-17", "2019-12-20")
    # Lexington SB 2019-12-20, Park SB 2010-10-17 and Park NB 2018-11-01 are all short days.
    assert report.partial_days == 3


def test_clean_table_has_fixed_columns_and_types() -> None:
    clean, _ = clean_counts(read_raw_counts(FIXTURE), RING, BUFFER_M)
    assert tuple(clean.columns) == CLEAN_COLUMNS
    for column in ("segmentId", "hour", "minute", "volume"):
        assert clean[column].dtype == "int64"
    first = clean.iloc[0]
    assert (first["segmentId"], first["direction"], first["date"]) == (35973, "SB", "2019-12-20")
    assert (first["hour"], first["minute"], first["volume"]) == (0, 0, 257)
    assert set(clean["direction"]) == {"NB", "SB"}


def test_rules_are_logged_with_counts_only(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="auris.demand.cleaning"):
        clean_counts(read_raw_counts(FIXTURE), RING, BUFFER_M)
    messages = [record.getMessage() for record in caplog.records]
    assert "rule zero_run dropped 5 rows" in messages
    assert "rule missing_or_invalid dropped 7 rows" in messages
    assert not any("LEXINGTON" in message for message in messages)


# --------------------------------------------------------------------------- missing or invalid


@pytest.mark.parametrize(
    "overrides",
    [
        {"vol": ""},
        {"vol": "abc"},
        {"vol": "-1"},
        {"vol": "12.5"},
        {"segmentid": ""},
        {"yr": ""},
        {"m": "13"},
        {"d": "31", "m": "11"},
        {"hh": "24"},
        {"mm": "10"},
        {"mm": "60"},
        {"direction": "XB"},
        {"direction": ""},
        {"wktgeom": "POINT EMPTY"},
    ],
)
def test_invalid_row_is_dropped(overrides: dict[str, str]) -> None:
    clean, report = clean_counts(_frame([_row(), _row(**{"hh": "8", **overrides})]), RING, BUFFER_M)
    assert _dropped(report)["missing_or_invalid"] == 1
    assert len(clean) == 1


def test_direction_and_numbers_are_trimmed_and_upper_cased() -> None:
    clean, report = clean_counts(_frame([_row(direction=" sb ", vol=" 42 ")]), RING, BUFFER_M)
    assert _dropped(report)["missing_or_invalid"] == 0
    assert (clean.loc[0, "direction"], clean.loc[0, "volume"]) == ("SB", 42)


# --------------------------------------------------------------------------- region


def _outside_point(distance_m: float) -> str:
    """A point distance_m outside the middle of the region's first edge (State Plane feet)."""
    ring = cleaning._to_state_plane(RING)
    (x1, y1), (x2, y2) = ring[0], ring[1]
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    cx = sum(x for x, _ in ring) / len(ring)
    cy = sum(y for _, y in ring) / len(ring)
    nx, ny = -(y2 - y1), x2 - x1
    if nx * (mx - cx) + ny * (my - cy) < 0:  # point the normal away from the centre
        nx, ny = -nx, -ny
    length = math.hypot(nx, ny)
    feet = distance_m * cleaning.FT_PER_M
    return f"POINT ({mx + nx / length * feet} {my + ny / length * feet})"


@pytest.mark.parametrize(
    ("distance_m", "buffer_m", "kept"),
    [(10, 20, True), (19, 20, True), (30, 20, False), (10, 0, False)],
)
def test_region_filter_uses_polygon_plus_buffer(distance_m: float, buffer_m: float, kept: bool) -> None:
    raw = _frame([_row(wktgeom=_outside_point(distance_m))])
    clean, report = clean_counts(raw, RING, buffer_m)
    assert len(clean) == (1 if kept else 0)
    assert _dropped(report)["outside_region"] == (0 if kept else 1)


def test_point_inside_polygon_is_kept_without_buffer() -> None:
    ring = cleaning._to_state_plane(RING)
    centre = f"POINT ({sum(x for x, _ in ring) / len(ring)} {sum(y for _, y in ring) / len(ring)})"
    clean, _ = clean_counts(_frame([_row(wktgeom=centre)]), RING, 0)
    assert len(clean) == 1


def test_lexington_49th_count_point_is_kept_only_by_the_buffer() -> None:
    # Segment 35973 lies on the E 49th St boundary: SCRUM-8 counted it thanks to buffer_m.
    assert len(clean_counts(_frame([_row()]), RING, BUFFER_M)[0]) == 1
    assert len(clean_counts(_frame([_row()]), RING, 0)[0]) == 0


def test_region_ring_of_a_bbox_region_is_closed() -> None:
    region = load_region_config(PILOT_CONFIG)
    bbox_region = cleaning.RegionConfig(**{**region.__dict__, "polygon": None, "bbox": (0, 1, 2, 3)})
    assert region_ring(bbox_region) == [(0, 1), (2, 1), (2, 3), (0, 3), (0, 1)]


# --------------------------------------------------------------------------- duplicates


def test_duplicate_interval_keeps_the_first_row() -> None:
    raw = _frame([_row(vol=257), _row(vol=300, requestid=2), _row(vol=257, direction="NB")])
    clean, report = clean_counts(raw, RING, BUFFER_M)
    assert _dropped(report)["duplicate"] == 1
    assert sorted(zip(clean["direction"], clean["volume"], strict=True)) == [("NB", 257), ("SB", 257)]


# --------------------------------------------------------------------------- zero runs


@pytest.mark.parametrize(
    ("volumes", "dropped"),
    [
        ([10, 0, 10], 0),  # a single zero is kept
        ([10, 0, 0, 0, 10], 0),  # 3 zeros = 45 minutes, kept
        ([10, 0, 0, 0, 0, 10], 4),  # 4 zeros = 1 hour, dropped
        ([0, 0, 0, 0, 0, 0], 6),
        ([0, 0, 0, 0, 5, 0, 0, 0, 0], 8),  # two separate runs
    ],
)
def test_zero_runs_of_one_hour_or_more_are_dropped(volumes: list[int], dropped: int) -> None:
    clean, report = clean_counts(_frame(_series(volumes)), RING, BUFFER_M)
    assert _dropped(report)["zero_run"] == dropped
    assert len(clean) == len(volumes) - dropped


def test_missing_interval_breaks_a_zero_run() -> None:
    rows = _series([0, 0]) + _series([0, 0], start_hour=1)  # 00:00, 00:15, gap, 01:00, 01:15
    _, report = clean_counts(_frame(rows), RING, BUFFER_M)
    assert _dropped(report)["zero_run"] == 0


def test_zero_run_does_not_join_two_directions() -> None:
    rows = _series([0, 0], direction="NB") + _series([0, 0], start_hour=0, direction="SB")
    _, report = clean_counts(_frame(rows), RING, BUFFER_M)
    assert _dropped(report)["zero_run"] == 0


def test_zero_run_continues_over_midnight() -> None:
    evening = _series([0, 0], start_hour=23)[0:2]
    evening = [{**row, "mm": str(int(row["mm"]) + 30)} for row in evening]  # 23:30, 23:45
    morning = _series([0, 0], d=21)  # 00:00, 00:15 next day
    _, report = clean_counts(_frame(evening + morning), RING, BUFFER_M)
    assert _dropped(report)["zero_run"] == 4


def test_unsorted_input_gives_the_same_result() -> None:
    rows = _series([0, 0, 0, 0, 10, 20])
    ordered, _ = clean_counts(_frame(rows), RING, BUFFER_M)
    shuffled, report = clean_counts(_frame(rows[::-1]), RING, BUFFER_M)
    assert _dropped(report)["zero_run"] == 4
    pd.testing.assert_frame_equal(ordered, shuffled)


def test_empty_input_gives_an_empty_table() -> None:
    clean, report = clean_counts(_frame([]), RING, BUFFER_M)
    assert clean.empty and tuple(clean.columns) == CLEAN_COLUMNS
    assert report.rows_out == 0 and report.date_min is None

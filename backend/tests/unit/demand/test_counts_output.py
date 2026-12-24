"""SCRUM-28: counts_clean.csv text and counts_clean.meta.json content."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from auris.demand.cleaning import (
    OUTPUT_COLUMNS,
    CleaningReport,
    RuleResult,
    _data_relative,
    build_meta,
    counts_to_csv,
)
from auris.storage.layout import DataLayout


def _counts() -> pd.DataFrame:
    return pd.DataFrame(
        [["1537171332#0", 139555, "NB", "2012-10-11", 7, 15, 210, 17.7]],
        columns=list(OUTPUT_COLUMNS),
    )


def test_csv_has_the_header_and_lf_line_endings() -> None:
    text = counts_to_csv(_counts())
    assert "\r" not in text
    assert text.splitlines() == [
        "edgeId,segmentId,direction,date,hour,minute,volume,matchDistanceM",
        "1537171332#0,139555,NB,2012-10-11,7,15,210,17.7",
    ]


def _report() -> CleaningReport:
    report = CleaningReport(rows_in=10, rows_out=7, partial_days=1)
    report.rules = [RuleResult("zero_run", "zeros", 3)]
    report.date_min, report.date_max = "2010-10-17", "2019-12-20"
    report.matches = [{"segmentId": 1, "direction": "NB", "street": "PARK AV",
                       "edgeId": None, "edgeName": None, "distanceM": None}]
    return report


def test_meta_records_source_network_rules_and_matches() -> None:
    meta = build_meta(
        _report(),
        source_file="demand/sources/atvc_pilot_raw.csv",
        source_sha256="a" * 64,
        base_network_sha256="b" * 64,
        buffer_m=20.0,
        max_distance_m=50.0,
        generated_at=datetime(2026, 12, 24, 10, 0, tzinfo=UTC),
    )
    assert meta["schemaVersion"] == 1
    assert meta["generatedAt"] == "2026-12-24T10:00:00Z"
    assert meta["output"] == {"file": "demand/counts_clean.csv", "columns": list(OUTPUT_COLUMNS)}
    assert meta["source"]["file"] == "demand/sources/atvc_pilot_raw.csv"
    assert meta["source"]["sha256"] == "a" * 64
    assert "7ym2-wayt" in meta["source"]["dataset"]
    assert meta["baseNetwork"] == {"file": "base_network/base.net.xml", "sha256": "b" * 64}
    assert meta["settings"]["regionBufferM"] == 20.0
    assert meta["settings"]["maxMatchDistanceM"] == 50.0
    assert (meta["rowsIn"], meta["rowsOut"], meta["partialDays"]) == (10, 7, 1)
    assert meta["dateRange"] == {"from": "2010-10-17", "to": "2019-12-20"}
    assert meta["rules"] == [{"rule": "zero_run", "description": "zeros", "droppedRows": 3}]
    assert meta["matches"][0]["edgeId"] is None
    json.dumps(meta, allow_nan=False)  # what atomic_write_json requires


def test_paths_outside_the_data_root_keep_only_the_file_name(tmp_path: Path) -> None:
    layout = DataLayout(tmp_path / "data")
    inside = layout.demand_dir() / "sources" / "a.csv"
    assert _data_relative(inside, layout) == "demand/sources/a.csv"
    assert _data_relative(tmp_path / "home" / "user" / "b.csv", layout) == "b.csv"

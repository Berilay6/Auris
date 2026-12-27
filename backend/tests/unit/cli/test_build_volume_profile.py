"""`python -m auris.cli.build_volume_profile`: exit codes and the files it writes."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from auris.cli import build_volume_profile
from auris.demand.cleaning import CLEAN_FILENAME, META_FILENAME, OUTPUT_COLUMNS, counts_to_csv
from auris.demand.volume_profile import PROFILE_FILENAME

COUNTS = pd.DataFrame(
    [["e1", 1, "NB", "2019-12-16", 7, minute, 100, 10.0] for minute in (0, 15, 30, 45)]
    + [["e1", 1, "NB", "2019-12-16", 8, minute, 120, 10.0] for minute in (0, 15, 30, 45)],
    columns=list(OUTPUT_COLUMNS),
)


def _seed(data_dir: Path, *, csv: bool = True, meta: bool = True) -> Path:
    demand = data_dir / "demand"
    demand.mkdir()
    if csv:
        (demand / CLEAN_FILENAME).write_text(counts_to_csv(COUNTS), encoding="utf-8")
    if meta:
        (demand / META_FILENAME).write_text(json.dumps({"source": {}}), encoding="utf-8")
    return demand


def test_writes_the_profile_and_logs_the_peak(auris_data_dir: Path, capsys) -> None:
    demand = _seed(auris_data_dir)
    assert build_volume_profile.main([]) == 0
    document = json.loads((demand / PROFILE_FILENAME).read_text(encoding="utf-8"))
    assert document["meta"]["peakSummary"]["edges"]["all"] == [
        {"edgeId": "e1", "volume": 880.0, "estimated": False, "minSampleDays": 1}
    ]
    out = capsys.readouterr().out
    assert "peak 07:00-09:00: e1 880.0 veh, min 1 point-days" in out
    assert "done: 1 edges" in out


@pytest.mark.parametrize(("csv", "meta", "missing"), [
    (False, True, CLEAN_FILENAME),
    (True, False, META_FILENAME),
])
def test_missing_input_exits_2_and_writes_nothing(
    auris_data_dir: Path, capsys, csv: bool, meta: bool, missing: str
) -> None:
    demand = _seed(auris_data_dir, csv=csv, meta=meta)
    assert build_volume_profile.main([]) == 2
    out = capsys.readouterr().out
    assert f"Cleaned traffic counts not found: demand/{missing}" in out
    assert "prepare_demand" in out
    assert not (demand / PROFILE_FILENAME).exists()


def test_counts_with_other_columns_exit_2(auris_data_dir: Path, capsys) -> None:
    demand = _seed(auris_data_dir)
    (demand / CLEAN_FILENAME).write_text("edgeId,vol\ne1,2\n", encoding="utf-8")
    assert build_volume_profile.main([]) == 2
    assert "missing columns" in capsys.readouterr().out
    assert not (demand / PROFILE_FILENAME).exists()

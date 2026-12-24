"""SCRUM-28: one command turns the raw counts into counts_clean.csv and its meta file.

Joins the cleaning rules, the real base.net.xml (edge matching) and the atomic
storage writes, like `docker compose run --rm --no-deps auris-backend
python -m auris.cli.prepare_demand` does with the real data.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
import sumolib

from auris.cli import prepare_demand
from auris.demand.cleaning import OUTPUT_COLUMNS, edge_bearing, grid_direction

pytestmark = pytest.mark.integration

TESTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = TESTS_DIR.parents[1]
FIXTURE = TESTS_DIR / "fixtures" / "atvc_counts.sample.csv"
BASE_NETWORK = REPO_ROOT / "auris-data" / "base_network"
PILOT_CONFIG = REPO_ROOT / "config" / "pilot_region.yaml"


@pytest.fixture
def seeded(auris_data_dir: Path) -> Path:
    sources = auris_data_dir / "demand" / "sources"
    sources.mkdir(parents=True)
    shutil.copyfile(FIXTURE, sources / "atvc_pilot_raw.csv")
    (auris_data_dir / "base_network").mkdir()
    for name in ("base.net.xml", "manifest.json"):
        shutil.copyfile(BASE_NETWORK / name, auris_data_dir / "base_network" / name)
    return auris_data_dir


def test_prepare_demand_writes_clean_counts_and_meta(seeded: Path) -> None:
    raw_before = (seeded / "demand" / "sources" / "atvc_pilot_raw.csv").read_bytes()

    assert prepare_demand.main(["--config", str(PILOT_CONFIG)]) == 0

    csv_path = seeded / "demand" / "counts_clean.csv"
    meta_path = seeded / "demand" / "counts_clean.meta.json"
    csv_bytes = csv_path.read_bytes()
    assert b"\r" not in csv_bytes
    counts = pd.read_csv(csv_path, dtype={"edgeId": str})
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    # The table
    assert tuple(counts.columns) == OUTPUT_COLUMNS
    assert len(counts) == 27 == meta["rowsOut"]
    net = sumolib.net.readNet(str(seeded / "base_network" / "base.net.xml"))
    for edge_id, direction in counts[["edgeId", "direction"]].drop_duplicates().itertuples(index=False):
        assert net.hasEdge(edge_id)
        assert grid_direction(edge_bearing(net.getEdge(edge_id))) == direction
    assert counts["hour"].between(0, 23).all() and set(counts["minute"]) <= {0, 15, 30, 45}

    # The meta file accounts for every raw row
    assert meta["rowsIn"] == 42
    assert meta["rowsIn"] - sum(r["droppedRows"] for r in meta["rules"]) == meta["rowsOut"]
    assert {r["rule"]: r["droppedRows"] for r in meta["rules"]} == {
        "missing_or_invalid": 7, "outside_region": 2, "duplicate": 1, "zero_run": 5,
        "unmatched": 0, "over_capacity": 0,
    }
    assert meta["source"]["file"] == "demand/sources/atvc_pilot_raw.csv"
    assert meta["source"]["sha256"] == hashlib.sha256(raw_before).hexdigest()
    manifest = json.loads((seeded / "base_network" / "manifest.json").read_text(encoding="utf-8"))
    assert meta["baseNetwork"]["sha256"] == manifest["base_network"]["sha256"]
    assert meta["dateRange"] == {"from": "2010-10-17", "to": "2019-12-20"}
    assert len(meta["matches"]) == 3

    # The raw file is only read; no temporary files are left behind
    assert (seeded / "demand" / "sources" / "atvc_pilot_raw.csv").read_bytes() == raw_before
    assert sorted(p.name for p in (seeded / "demand").iterdir()) == [
        "counts_clean.csv", "counts_clean.meta.json", "sources",
    ]

    # A second run gives the same table
    assert prepare_demand.main(["--config", str(PILOT_CONFIG)]) == 0
    assert csv_path.read_bytes() == csv_bytes

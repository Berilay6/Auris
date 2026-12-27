"""Raw counts -> counts_clean.csv -> volume_profile.json with the real cleaning step.

Joins the cleaning rules, the real base.net.xml and the profile builder, like
running `prepare_demand` and then `build_volume_profile` on the real data. The
expected volumes are computed by hand from tests/fixtures/atvc_counts.sample.csv.
"""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest

from auris.cli import build_volume_profile, prepare_demand
from auris.demand.volume_profile import PROFILE_FILENAME, load_volume_profile
from auris.demand.volume_profile import build_volume_profile as build
from auris.network.bootstrap import sha256_of
from auris.storage.layout import DataLayout

pytestmark = pytest.mark.integration

TESTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = TESTS_DIR.parents[1]
FIXTURE = TESTS_DIR / "fixtures" / "atvc_counts.sample.csv"
BASE_NETWORK = REPO_ROOT / "auris-data" / "base_network"
PILOT_CONFIG = REPO_ROOT / "config" / "pilot_region.yaml"

LEXINGTON_SB = "458180187#0"  # 35973 SB, Friday 2019-12-20
PARK_NB = "1523390073#0"  # 158736 NB, Thursday 2018-11-01
PARK_SB = "1499498641#0"  # 158736 SB, Sunday 2010-10-17


@pytest.fixture
def profile_document(auris_data_dir: Path) -> dict:
    sources = auris_data_dir / "demand" / "sources"
    sources.mkdir(parents=True)
    shutil.copyfile(FIXTURE, sources / "atvc_pilot_raw.csv")
    (auris_data_dir / "base_network").mkdir()
    for name in ("base.net.xml", "manifest.json"):
        shutil.copyfile(BASE_NETWORK / name, auris_data_dir / "base_network" / name)

    assert prepare_demand.main(["--config", str(PILOT_CONFIG)]) == 0
    assert build_volume_profile.main([]) == 0
    path = auris_data_dir / "demand" / PROFILE_FILENAME
    return json.loads(path.read_text(encoding="utf-8"))


def _volumes(document: dict, edge: str, day_type: str) -> list:
    return document["edges"][edge]["profiles"][day_type]["volume"]


def test_profile_has_the_hand_computed_hourly_volumes(profile_document: dict) -> None:
    assert sorted(profile_document["edges"]) == sorted([LEXINGTON_SB, PARK_NB, PARK_SB])

    lexington = _volumes(profile_document, LEXINGTON_SB, "weekday")
    assert lexington[:4] == [946.0, 630.0, 460.0, 190.0]  # 03:00 from 2 slots: (0 + 95) / 2 * 4
    assert profile_document["edges"][LEXINGTON_SB]["profiles"]["weekday"]["estimated"][:4] == [
        False, False, False, True,
    ]
    assert _volumes(profile_document, LEXINGTON_SB, "weekend") == [None] * 24

    park_sb = _volumes(profile_document, PARK_SB, "weekend")
    assert park_sb[1:5] == [160.0, 200.0, 0.0, 0.0]  # all from partial hours
    assert _volumes(profile_document, PARK_SB, "weekday") == [None] * 24

    assert _volumes(profile_document, PARK_NB, "all")[7] == 1260.0


def test_meta_points_to_the_clean_counts_it_was_built_from(
    profile_document: dict, auris_data_dir: Path
) -> None:
    demand = auris_data_dir / "demand"
    clean_meta = json.loads((demand / "counts_clean.meta.json").read_text(encoding="utf-8"))
    source = profile_document["meta"]["source"]
    assert source["file"] == "demand/counts_clean.csv"
    assert source["sha256"] == sha256_of(demand / "counts_clean.csv")
    assert source["rows"] == clean_meta["rowsOut"] == 27
    assert source["cleanMeta"]["rawSha256"] == clean_meta["source"]["sha256"]
    assert source["cleanMeta"]["baseNetworkSha256"] == clean_meta["baseNetwork"]["sha256"]
    # No edge of the sample covers both 07:00 and 08:00, so nothing is invented for the peak.
    assert profile_document["meta"]["peakSummary"]["edges"]["all"] == []


def test_range_totals_from_the_written_file(profile_document: dict, auris_data_dir: Path) -> None:
    profile = load_volume_profile(DataLayout(auris_data_dir))
    assert profile.volume_for_range(LEXINGTON_SB, 0, 3) == 2036.0
    assert profile.volume_for_range(PARK_NB, 7, 8) == 1260.0
    assert profile.volume_for_range(PARK_NB) is None  # 08:00 not counted
    assert profile.volume_for_range("not-counted") is None


def test_same_input_gives_the_same_file(profile_document: dict, auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    path = layout.demand_dir() / PROFILE_FILENAME
    now = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
    build(layout, now=now)
    first = path.read_bytes()
    build(layout, now=now)
    assert path.read_bytes() == first
    assert sorted(p.name for p in layout.demand_dir().iterdir()) == [
        "counts_clean.csv", "counts_clean.meta.json", "sources", PROFILE_FILENAME,
    ]

"""SCRUM-28: `python -m auris.cli.prepare_demand` refuses inputs it cannot use."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from auris.cli import prepare_demand

TESTS_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = TESTS_DIR.parents[1]
FIXTURE = TESTS_DIR / "fixtures" / "atvc_counts.sample.csv"
BASE_NETWORK = REPO_ROOT / "auris-data" / "base_network"
PILOT_CONFIG = REPO_ROOT / "config" / "pilot_region.yaml"


def _seed(data_dir: Path, *, raw: bool = True, network: bool = True) -> None:
    if raw:
        sources = data_dir / "demand" / "sources"
        sources.mkdir(parents=True)
        shutil.copyfile(FIXTURE, sources / "atvc_pilot_raw.csv")
    if network:
        target = data_dir / "base_network"
        target.mkdir()
        for name in ("base.net.xml", "manifest.json"):
            shutil.copyfile(BASE_NETWORK / name, target / name)


def _outputs(data_dir: Path) -> list[Path]:
    return [p for p in (data_dir / "demand").glob("counts_clean*")] if (data_dir / "demand").exists() else []


def _run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = prepare_demand.main(["--config", str(PILOT_CONFIG), *args])
    return code, capsys.readouterr().out


def test_missing_raw_file_exits_2_and_writes_nothing(auris_data_dir: Path, capsys) -> None:
    _seed(auris_data_dir, raw=False)
    code, out = _run(capsys)
    assert code == 2
    assert "Raw traffic counts not found: demand/sources/atvc_pilot_raw.csv" in out
    assert "scrum8_explore.py" in out
    assert _outputs(auris_data_dir) == []


def test_raw_file_with_other_columns_exits_2(auris_data_dir: Path, capsys) -> None:
    _seed(auris_data_dir)
    wrong = auris_data_dir / "demand" / "sources" / "wrong.csv"
    wrong.write_text("segmentid,vol\n1,2\n", encoding="utf-8")
    code, out = _run(capsys, "--source", str(wrong))
    assert code == 2 and "missing columns" in out
    assert _outputs(auris_data_dir) == []


def test_missing_base_network_exits_2(auris_data_dir: Path, capsys) -> None:
    _seed(auris_data_dir, network=False)
    code, out = _run(capsys)
    assert code == 2 and "base.net.xml" in out
    assert _outputs(auris_data_dir) == []


def test_base_network_that_differs_from_the_manifest_exits_2(auris_data_dir: Path, capsys) -> None:
    _seed(auris_data_dir)
    manifest_path = auris_data_dir / "base_network" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["base_network"]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    code, out = _run(capsys)
    assert code == 2 and "SHA-256 mismatch" in out
    assert _outputs(auris_data_dir) == []

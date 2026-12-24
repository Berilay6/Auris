"""SCRUM-28: the pandas pin and the NYC Open Data notice (HLD §3.5.4)."""

from __future__ import annotations

import re
from importlib.metadata import version
from pathlib import Path

import pytest

# backend/tests/unit/demand/<this file> -> parents[4] is the repo root
REPO_ROOT = Path(__file__).resolve().parents[4]
API_REQUIREMENTS = REPO_ROOT / "backend" / "requirements" / "api.txt"
NOTICES = REPO_ROOT / "THIRD_PARTY_NOTICES.md"


def _pinned(package: str) -> str:
    text = API_REQUIREMENTS.read_text(encoding="utf-8")
    match = re.search(rf"^{package}==(\S+)\s*$", text, flags=re.MULTILINE)
    assert match, f"{package} must be pinned with == in {API_REQUIREMENTS.name}"
    return match.group(1)


def test_installed_pandas_matches_the_pin() -> None:
    # Fails when requirements changed but the image was not rebuilt.
    assert version("pandas") == _pinned("pandas")


def test_notices_name_the_nyc_traffic_counts_and_pandas() -> None:
    if not NOTICES.is_file():
        pytest.skip("THIRD_PARTY_NOTICES.md is not mounted in this container")
    content = NOTICES.read_text(encoding="utf-8")
    assert "Automated Traffic Volume Counts" in content
    assert "7ym2-wayt" in content
    assert "NYC DOT" in content
    assert "https://www.nyc.gov/home/terms-of-use.page" in content
    assert f"| pandas | {_pinned('pandas')} | BSD-3-Clause |" in content
    # The OSM section must stay (test_bootstrap.py checks it too).
    assert "ODbL" in content

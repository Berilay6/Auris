"""No backend code may start a shell (SCRUM-24, HLD §3.5.3)."""

from __future__ import annotations

import re
from pathlib import Path

AURIS_DIR = Path(__file__).resolve().parents[2] / "auris"
FORBIDDEN = re.compile(r"shell\s*=\s*True|os\.system\s*\(|os\.popen\s*\(")


# Scans every Python file under backend/auris/ for calls that would use a shell.
def test_no_shell_calls_in_backend_code() -> None:
    hits = [
        f"{path.relative_to(AURIS_DIR)}:{number}: {line.strip()}"
        for path in sorted(AURIS_DIR.rglob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if FORBIDDEN.search(line)
    ]
    assert hits == []

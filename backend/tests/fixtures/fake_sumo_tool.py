"""Fake SUMO tool for the unit tests of auris.sumo.cli (SCRUM-24).

It replaces the real SUMO binary, so the tests are fast and need no SUMO.
Options (all optional, done in this order):
  --echo-args FILE   write every argument it got to FILE, one per line
  --pid-file FILE    write its process id to FILE
  --write FILE       write a small text to FILE; can be given more than once
  --lines N          print N numbered lines ("line 1" ... "line N") to stderr
  --ignore-sigterm   keep running after SIGTERM (only SIGKILL stops it)
  --sleep S          sleep S seconds
  --exit CODE        exit with CODE (default 0)
"""

from __future__ import annotations

import os
import signal
import sys
import time
from pathlib import Path


def _values(argv: list[str], name: str) -> list[str]:
    return [argv[i + 1] for i, arg in enumerate(argv[:-1]) if arg == name]


def _value(argv: list[str], name: str, default: str) -> str:
    values = _values(argv, name)
    return values[-1] if values else default


def main(argv: list[str]) -> int:
    for path in _values(argv, "--echo-args"):
        Path(path).write_text("\n".join(argv) + "\n", encoding="utf-8")
    for path in _values(argv, "--pid-file"):
        Path(path).write_text(str(os.getpid()), encoding="utf-8")
    for path in _values(argv, "--write"):
        Path(path).write_text("<partial/>\n", encoding="utf-8")
    for number in range(1, int(_value(argv, "--lines", "0")) + 1):
        print(f"line {number}", file=sys.stderr)
    sys.stderr.flush()
    if "--ignore-sigterm" in argv:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    time.sleep(float(_value(argv, "--sleep", "0")))
    return int(_value(argv, "--exit", "0"))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

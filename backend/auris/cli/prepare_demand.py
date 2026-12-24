"""Prepare the cleaned traffic counts in one command (SCRUM-28; HLD AS4, TH6).

Reads `demand/sources/atvc_pilot_raw.csv` (NYC DOT counts, downloaded with
`scripts/scrum8_explore.py`), cleans it, matches every count to a
`base.net.xml` edge and writes `demand/counts_clean.csv` and
`demand/counts_clean.meta.json`.

Usage (Docker, from the repo root):

    docker compose run --rm --no-deps auris-backend python -m auris.cli.prepare_demand
    docker compose run --rm --no-deps auris-backend python -m auris.cli.prepare_demand \
        --source /data/demand/sources/other.csv

Exit codes: 0 done, 2 an input is missing or cannot be used.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from auris.core.config import get_settings
from auris.core.logging import setup_logging
from auris.demand.cleaning import RawSchemaError, prepare_counts
from auris.network.bootstrap import ConfigError
from auris.network.copy_manager import BaseNetworkUnavailableError
from auris.storage.layout import DataLayout

log = logging.getLogger("auris.cli.prepare_demand")

PILOT_REGION_FILE = "pilot_region.yaml"


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m auris.cli.prepare_demand",
        description="Clean the NYC traffic counts and match them to base.net.xml edges.",
    )
    p.add_argument(
        "--source",
        type=Path,
        help="raw counts CSV (default: <data root>/demand/sources/atvc_pilot_raw.csv)",
    )
    p.add_argument(
        "--config",
        type=Path,
        help=f"pilot region config (default: <AURIS_CONFIG_DIR>/{PILOT_REGION_FILE})",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging()
    config = args.config or get_settings().AURIS_CONFIG_DIR / PILOT_REGION_FILE
    try:
        meta = prepare_counts(DataLayout.from_env(), config, source=args.source)
    except (
        FileNotFoundError,
        RawSchemaError,
        ConfigError,
        BaseNetworkUnavailableError,
    ) as exc:
        log.error("%s", exc)
        return 2
    dropped = ", ".join(f"{r['rule']}={r['droppedRows']}" for r in meta["rules"])
    log.info("done: %d of %d rows kept (%s)", meta["rowsOut"], meta["rowsIn"], dropped)
    return 0


if __name__ == "__main__":
    sys.exit(main())

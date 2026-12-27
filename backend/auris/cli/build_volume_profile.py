"""Build the hourly volume profiles of the cleaned traffic counts (HLD AS4, TH6; R7).

Reads `demand/counts_clean.csv` and `demand/counts_clean.meta.json` (written by
`python -m auris.cli.prepare_demand`) and writes `demand/volume_profile.json`.

Usage (Docker, from the repo root):

    docker compose run --rm --no-deps auris-backend python -m auris.cli.build_volume_profile

Exit codes: 0 done, 2 an input is missing or cannot be used.
"""

from __future__ import annotations

import argparse
import logging
import sys

from auris.core.logging import setup_logging
from auris.demand.volume_profile import PROFILE_FILENAME, CountsSchemaError, build_volume_profile
from auris.storage.layout import DataLayout

log = logging.getLogger("auris.cli.build_volume_profile")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m auris.cli.build_volume_profile",
        description=(
            "Turn demand/counts_clean.csv into hourly volume profiles per edge "
            f"(demand/{PROFILE_FILENAME})."
        ),
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    parse_args(argv)
    setup_logging()
    try:
        document = build_volume_profile(DataLayout.from_env())
    except (FileNotFoundError, CountsSchemaError) as exc:
        log.error("%s", exc)
        return 2
    summary = document["meta"]["peakSummary"]
    window = f"{summary['range']['start']:02d}:00-{summary['range']['end']:02d}:00"
    for item in summary["edges"]["all"]:
        flag = " (estimated)" if item["estimated"] else ""
        log.info(
            "peak %s: %s %.1f veh, min %d point-days%s",
            window, item["edgeId"], item["volume"], item["minSampleDays"], flag,
        )
    log.info("done: %d edges", document["meta"]["edgeCount"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

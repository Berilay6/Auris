"""Export SUMO `base.net.xml` edges as a WGS84 GeoJSON file for manual inspection (SCRUM-19).

The frontend does not read this file: the map loads the network from
`GET /api/network` (SCRUM-33). Use the output only to look at the network in a
GeoJSON viewer, so `--output` is required and has no default inside the repo.

Usage (from the backend/ directory):

    python -m auris.cli.export_geojson --output /tmp/network.geojson
    python -m auris.cli.export_geojson --input ../auris-data/base_network/base.net.xml --output /tmp/network.geojson
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from auris.network.geojson_exporter import export_network_geojson
from auris.storage.layout import DataLayout

log = logging.getLogger("auris.export_geojson")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    default_input = DataLayout.from_env().base_network_dir() / "base.net.xml"
    p = argparse.ArgumentParser(
        prog="python -m auris.cli.export_geojson",
        description="Convert SUMO base.net.xml into a WGS84 GeoJSON FeatureCollection.",
    )
    p.add_argument(
        "--input",
        type=Path,
        default=default_input,
        help="input SUMO .net.xml file (default: <data-dir>/base_network/base.net.xml)",
    )
    p.add_argument(
        "--output",
        type=Path,
        required=True,
        help="output GeoJSON path (required; the frontend loads GET /api/network instead)",
    )
    p.add_argument(
        "--no-junctions",
        action="store_true",
        help="use raw edge shapes without extending to junction centers",
    )
    p.add_argument(
        "--precision",
        type=int,
        default=6,
        help="decimal precision for WGS84 coordinates (default: 6)",
    )
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    try:
        geojson = export_network_geojson(
            args.input.resolve(),
            args.output.resolve(),
            include_junctions=not args.no_junctions,
            precision=args.precision,
        )
    except FileNotFoundError as exc:
        log.error("%s", exc)
        return 2

    out_path = args.output.resolve()
    log.info(
        "Wrote: %s (%d features, %d bytes)",
        out_path,
        len(geojson["features"]),
        out_path.stat().st_size,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

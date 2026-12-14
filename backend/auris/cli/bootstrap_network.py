"""CLI entry point for the HLD §3.2.4 base-network bootstrap pipeline (SCRUM-5, SCRUM-30).

Downloads the pilot region's drive network from OpenStreetMap via OSMnx, converts it to
`base.net.xml` via SUMO `netconvert`, and writes `base_network/manifest.json` atomically.

Usage (from the `backend/` directory):

    python -m auris.cli.bootstrap_network            # initialize empty base_network/
    python -m auris.cli.bootstrap_network --force    # overwrite existing base_network/ files
    python -m auris.cli.bootstrap_network --output-dir D:/shared/auris-data
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from auris.network.bootstrap import (
    DEFAULT_NETCCFG,
    DEFAULT_PILOT_CONFIG,
    DEFAULT_TYPEMAP,
    MANIFEST_FILENAME,
    ConfigError,
    bootstrap_network,
)
from auris.storage.layout import DataLayout
from auris.sumo.cli import SumoCommandError, SumoNotFoundError

log = logging.getLogger("auris.cli.bootstrap_network")

REPO_ROOT = Path(__file__).resolve().parents[3]


def resolve_layout(cli_value: str | None) -> DataLayout:
    """Resolve `DataLayout`: explicit `--output-dir` if given, otherwise `DataLayout.from_env()`."""
    if cli_value:
        p = Path(cli_value)
        return DataLayout(p if p.is_absolute() else (REPO_ROOT / p).resolve())
    return DataLayout.from_env()


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m auris.cli.bootstrap_network",
        description=(
            "Initialize auris-data/base_network/ (OSM download -> SUMO netconvert -> manifest.json)."
        ),
    )
    p.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_PILOT_CONFIG,
        help=f"pilot region config (default: {DEFAULT_PILOT_CONFIG})",
    )
    p.add_argument(
        "--netccfg",
        type=Path,
        default=DEFAULT_NETCCFG,
        help=f"netconvert config (default: {DEFAULT_NETCCFG})",
    )
    p.add_argument(
        "--typemap",
        type=Path,
        default=DEFAULT_TYPEMAP,
        help=f"OSM speed typemap override (default: {DEFAULT_TYPEMAP})",
    )
    p.add_argument(
        "--no-typemap",
        action="store_true",
        help="do not apply custom speed typemap override",
    )
    p.add_argument(
        "--output-dir",
        help="data root directory (default: DataLayout.from_env())",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="overwrite existing base_network/ outputs",
    )
    p.add_argument(
        "--no-cache",
        action="store_true",
        help="bypass the OSMnx HTTP cache (re-fetch from Overpass)",
    )
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    layout = resolve_layout(args.output_dir)
    pilot_config_path = args.config.resolve()
    netccfg_path = args.netccfg.resolve()
    typemap_path = None if args.no_typemap else args.typemap.resolve()

    try:
        manifest = bootstrap_network(
            layout=layout,
            pilot_config_path=pilot_config_path,
            netccfg_path=netccfg_path,
            typemap_path=typemap_path,
            force=args.force,
            use_cache=not args.no_cache,
        )
    except FileExistsError as exc:
        log.error("%s", exc)
        return 1
    except (ConfigError, FileNotFoundError, ValueError, SumoNotFoundError) as exc:
        log.error("%s", exc)
        return 2
    except SumoCommandError as exc:
        log.error("%s", exc)
        return 3
    except Exception as exc:  # network / Overpass runtime errors
        log.error("Bootstrap failed: %s", exc)
        return 3

    base_net = manifest["base_network"]
    log.info(
        "Bootstrap complete: %s (sha256=%s, %d edges, %d junctions) + %s",
        layout.base_network_dir() / base_net["file"],
        base_net["sha256"],
        base_net["total_edges"],
        base_net["total_junctions"],
        layout.base_network_dir() / MANIFEST_FILENAME,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Thin wrappers around run_tool() for the four SUMO tools (SCRUM-24).

Each wrapper adds the tool's config file with "-c", uses the tool's default
time limit and passes everything to auris.sumo.cli.run_tool(), which does the
safety checks.

The `config` argument:
- DEFAULT_CONFIG: use the tool's default file in <AURIS_CONFIG_DIR>/sumo/.
- None: run without a config file; give all settings in `args`.
- a path: use this config file. A relative path is read from the work folder.
A missing or empty config file raises SumoConfigError before the tool starts.
Settings in `args` override the same settings in the config file.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from auris.core.config import get_settings
from auris.sumo.cli import ToolRun, run_tool

NETCONVERT_TIMEOUT_SECONDS = 60
OD2TRIPS_TIMEOUT_SECONDS = 60


class _DefaultConfig:
    """Marker value meaning "use the tool's default config file"."""

    def __repr__(self) -> str:
        return "DEFAULT_CONFIG"


DEFAULT_CONFIG = _DefaultConfig()

ConfigArg = str | os.PathLike[str] | _DefaultConfig | None
Args = Sequence[str | os.PathLike[str]]
WorkDir = str | os.PathLike[str]


class SumoConfigError(ValueError):
    """A SUMO config file is missing or empty."""


def netconvert(
    workdir: WorkDir,
    args: Args = (),
    *,
    config: ConfigArg = None,
    timeout: float = NETCONVERT_TIMEOUT_SECONDS,
    job_id: str | None = None,
) -> ToolRun:
    """Run netconvert. No default config file: netconvert.netccfg is only for the base network."""
    return run_tool("netconvert", [*_config_args(config, None, workdir), *args], workdir, timeout, job_id)


def od2trips(
    workdir: WorkDir,
    args: Args = (),
    *,
    config: ConfigArg = DEFAULT_CONFIG,
    timeout: float = OD2TRIPS_TIMEOUT_SECONDS,
    job_id: str | None = None,
) -> ToolRun:
    """Run od2trips. Default config: config/sumo/od2trips.od2tcfg."""
    return run_tool(
        "od2trips", [*_config_args(config, "od2trips.od2tcfg", workdir), *args], workdir, timeout, job_id
    )


def duarouter(
    workdir: WorkDir,
    args: Args = (),
    *,
    config: ConfigArg = DEFAULT_CONFIG,
    timeout: float | None = None,
    job_id: str | None = None,
) -> ToolRun:
    """Run duarouter. Default config: config/sumo/duarouter.duarcfg.

    Default time limit: SIMULATION_TIMEOUT_SECONDS.
    """
    return run_tool(
        "duarouter",
        [*_config_args(config, "duarouter.duarcfg", workdir), *args],
        workdir,
        _simulation_timeout(timeout),
        job_id,
    )


def sumo(
    workdir: WorkDir,
    config: str | os.PathLike[str],
    args: Args = (),
    *,
    timeout: float | None = None,
    job_id: str | None = None,
) -> ToolRun:
    """Run sumo with the job's rendered sumo.sumocfg (required).

    The template in config/sumo/ cannot be used directly: it must be filled in
    for each job first. Default time limit: SIMULATION_TIMEOUT_SECONDS.
    """
    return run_tool(
        "sumo", [*_config_args(config, None, workdir), *args], workdir, _simulation_timeout(timeout), job_id
    )


def _config_args(config: ConfigArg, default_name: str | None, workdir: WorkDir) -> list[str]:
    """Return ["-c", <checked config path>], or [] when config is None."""
    if config is None:
        return []
    if isinstance(config, _DefaultConfig):
        if default_name is None:
            raise SumoConfigError("this tool has no default config file; pass config=<path>")
        path = get_settings().AURIS_CONFIG_DIR / "sumo" / default_name
    else:
        path = Path(workdir) / config  # an absolute path replaces workdir
    if not path.is_file():
        raise SumoConfigError(f"SUMO config file not found: {path}")
    if not path.read_text(encoding="utf-8").strip():
        raise SumoConfigError(f"SUMO config file is empty: {path}")
    return ["-c", str(path)]


def _simulation_timeout(timeout: float | None) -> float:
    return timeout if timeout is not None else get_settings().SIMULATION_TIMEOUT_SECONDS

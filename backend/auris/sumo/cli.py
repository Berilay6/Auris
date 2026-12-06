"""Thin subprocess wrappers for Eclipse SUMO CLI binaries (netconvert, sumo, duarouter, sumo-gui).

Follows HLD MK1 (SUMO as a black-box CLI tool). Binary and SUMO_HOME discovery works across:
  1. `$SUMO_HOME` environment variable (e.g. Docker container)
  2. Native installation bundled inside pip-installed `eclipse-sumo` (`sumo.SUMO_HOME`)
  3. Active Python environment's Scripts/bin folder
  4. System `PATH`
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import time
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from auris.core.config import get_settings
from auris.core.logging import get_job_logger
from auris.storage.layout import DataLayout


class SumoNotFoundError(FileNotFoundError):
    """Raised when a required SUMO executable or SUMO_HOME cannot be located."""


class SumoCommandError(RuntimeError):
    """Raised when a SUMO CLI command exits with a non-zero status."""

    def __init__(self, cmd: list[str], returncode: int, stderr: str) -> None:
        self.cmd = cmd
        self.returncode = returncode
        self.stderr = stderr
        super().__init__(
            f"SUMO command failed (exit={returncode}): {' '.join(cmd)}\n{stderr.strip()}"
        )


def find_sumo_home() -> Path:
    """Resolve SUMO_HOME: environment variable if set, otherwise `import sumo; sumo.SUMO_HOME`."""
    env_home = os.environ.get("SUMO_HOME")
    if env_home:
        path = Path(env_home).resolve()
        if path.is_dir():
            return path
        raise SumoNotFoundError(f"SUMO_HOME points to a missing directory: {path}")

    try:
        import sumo  # type: ignore[import-not-found]

        pkg_home = getattr(sumo, "SUMO_HOME", None)
        if pkg_home:
            path = Path(pkg_home).resolve()
            if path.is_dir():
                return path
    except ImportError:
        pass

    raise SumoNotFoundError(
        "SUMO_HOME is not set and `eclipse-sumo` package is not installed. "
        "Install `eclipse-sumo==1.28.0` or set SUMO_HOME."
    )


def find_sumo_binary(name: str) -> Path:
    """Locate a SUMO binary (e.g. 'netconvert', 'sumo', 'sumo-gui', 'duarouter')."""
    suffixes = (".exe", "") if os.name == "nt" else ("",)
    candidates: list[Path] = []

    # 1. Native binary bundled inside pip-installed `eclipse-sumo` (avoids pythonw.exe wrapper issues on Windows)
    try:
        import sumo  # type: ignore[import-not-found]

        pkg_home = getattr(sumo, "SUMO_HOME", None)
        if pkg_home:
            for sfx in suffixes:
                candidates.append(Path(pkg_home) / "bin" / f"{name}{sfx}")
    except ImportError:
        pass

    # 2. $SUMO_HOME/bin
    sumo_home = os.environ.get("SUMO_HOME")
    if sumo_home:
        for sfx in suffixes:
            candidates.append(Path(sumo_home) / "bin" / f"{name}{sfx}")

    # 3. Active Python venv/bin directory
    py_bin = Path(sys.executable).resolve().parent
    for sfx in suffixes:
        candidates.append(py_bin / f"{name}{sfx}")

    for cand in candidates:
        if cand.is_file():
            return cand

    # 4. System PATH
    found = shutil.which(name)
    if found:
        return Path(found).resolve()

    raise SumoNotFoundError(
        f"SUMO binary '{name}' not found. Install Eclipse SUMO (or `pip install eclipse-sumo`) "
        f"or set SUMO_HOME."
    )


def get_binary_version(binary: Path) -> str:
    """Return the first version line reported by `<binary> --version`."""
    res = subprocess.run(
        [str(binary), "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    first_line = (res.stdout or res.stderr).strip().splitlines()
    return first_line[0].strip() if first_line else "unknown"


def run_netconvert(
    netccfg: Path,
    *,
    osm_file: Path | None = None,
    output_file: Path | None = None,
    extra_args: list[str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run `netconvert` using a `.netccfg` file and optional path overrides."""
    netconvert = find_sumo_binary("netconvert")
    cmd = [str(netconvert), "-c", str(netccfg)]
    if osm_file is not None:
        cmd += ["--osm-files", str(osm_file)]
    if output_file is not None:
        cmd += ["--output-file", str(output_file)]
    if extra_args:
        cmd += list(extra_args)

    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise SumoCommandError(cmd, res.returncode, res.stderr)
    return res


# ---------------------------------------------------------------------------
# Safe SUMO adaptor (SCRUM-24; HLD MK1, §3.2.3, §3.5.3, §3.6.3, §3.7.2)
#
# Every SUMO call of the running system goes through run_tool(). The helpers
# above (find_sumo_binary, run_netconvert, ...) stay for the offline
# base-network tool (auris.cli.build_base_network).
# ---------------------------------------------------------------------------

ALLOWED_TOOLS = frozenset({"netconvert", "od2trips", "duarouter", "sumo"})
LOGS_DIRNAME = "logs"
LOGGER_NAME = "auris.sumo"
# Seconds between SIGTERM and SIGKILL when a tool must be stopped (HLD §3.7.2).
TERMINATE_GRACE_SECONDS = 5
# Number of last output lines in the SubprocessFailed summary.
SUMMARY_LINES = 20
TIMEOUT_SUGGESTION = "Narrow the time range or reduce the number of interventions."
# Only argument parts that contain one of these can point outside the work folder.
_PATH_MARKERS = ("/", "\\", "..")


class SumoToolError(RuntimeError):
    """Base class of SUMO tool errors that a retry cannot fix (HLD §3.6.3)."""


class SubprocessFailed(SumoToolError):
    """The tool exited with a non-zero code. The job fails and is not retried."""

    def __init__(self, tool: str, returncode: int, summary: str, log_path: Path) -> None:
        self.tool = tool
        self.returncode = returncode
        self.summary = summary
        self.log_path = log_path
        super().__init__(f"{tool} failed (exit code {returncode}). Last output:\n{summary}")


class SubprocessTimeout(SumoToolError):
    """The tool did not finish in time and was stopped. Partial outputs were removed."""

    def __init__(self, tool: str, timeout: float, log_path: Path) -> None:
        self.tool = tool
        self.timeout = timeout
        self.log_path = log_path
        self.suggestion = TIMEOUT_SUGGESTION
        super().__init__(f"{tool} did not finish within {timeout:g} s. {TIMEOUT_SUGGESTION}")


class ToolNotAllowedError(ValueError):
    """The tool name is not in ALLOWED_TOOLS."""


class PathNotAllowedError(ValueError):
    """The work folder or a path in the arguments is outside the allowed folders."""


@dataclass(frozen=True)
class ToolRun:
    """Result of a successful run_tool() call."""

    tool: str
    duration_seconds: float
    log_path: Path


def run_tool(
    tool: str,
    args: Sequence[str | os.PathLike[str]],
    workdir: str | os.PathLike[str],
    timeout: float | None = None,
    job_id: str | None = None,
) -> ToolRun:
    """Run one SUMO tool safely and wait until it ends.

    Safety rules (HLD §3.5.3):
    - `tool` must be in ALLOWED_TOOLS (closed list).
    - The command is an argument list and no shell is used (shell=False), so
      characters such as ";", "&&" or "$(...)" stay plain text.
    - The work folder must be inside the data root and outside base_network/.
    - Every argument part that can leave the work folder must point into the
      work folder, base_network/ or the config folder.
    - After `timeout` seconds (default: SIMULATION_TIMEOUT_SECONDS) the tool is
      stopped: SIGTERM first, SIGKILL after TERMINATE_GRACE_SECONDS.

    The tool's stdout and stderr are appended to <workdir>/logs/<tool>.log while
    it runs. Short status lines go to the "auris.sumo" logger with the job id.

    Raises:
        ToolNotAllowedError: `tool` is not in the closed list. Nothing is started.
        PathNotAllowedError: a folder or path is not allowed. Nothing is started.
        SubprocessFailed: the tool exited with a non-zero code.
        SubprocessTimeout: the tool ran too long; files it created or changed
            were removed (logs/ is kept).
    """
    if tool not in ALLOWED_TOOLS:
        raise ToolNotAllowedError(f"tool {tool!r} is not allowed; use one of {sorted(ALLOWED_TOOLS)}")
    if timeout is None:
        timeout = get_settings().SIMULATION_TIMEOUT_SECONDS
    if timeout <= 0:
        raise ValueError(f"timeout must be positive, got {timeout}")

    layout = DataLayout.from_env()
    work = _check_workdir(Path(workdir), layout)
    arg_list = [os.fspath(arg) for arg in args]
    roots = _allowed_roots(work, layout)
    for arg in arg_list:
        _check_arg_paths(arg, work, roots)

    logger = get_job_logger(LOGGER_NAME, job_id)
    log_path = work / LOGS_DIRNAME / f"{tool}.log"
    log_path.parent.mkdir(exist_ok=True)
    before = _snapshot(work)
    command = [*_tool_command(tool), *arg_list]

    # The log grows while the tool runs, so it is not written with atomic_write_*.
    with log_path.open("ab") as log_file:
        log_file.write(_header(tool, arg_list, job_id))
        log_file.flush()
        run_start = log_file.tell()
        logger.info("%s started", tool)
        started = time.monotonic()
        process = subprocess.Popen(
            command,
            cwd=work,
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            shell=False,
        )
        try:
            returncode = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _stop(process)
            removed = _remove_partial_outputs(work, before)
            _write_line(log_file, f"=== {tool} stopped: no result after {timeout:g} s ===")
            logger.warning(
                "%s stopped after %g s; %d partial output file(s) removed", tool, timeout, len(removed)
            )
            raise SubprocessTimeout(tool, timeout, log_path) from None
        except BaseException:
            # For example the worker is shutting down: never leave the tool running.
            _stop(process)
            raise
        duration = time.monotonic() - started
        summary = _tail(log_path, run_start, SUMMARY_LINES) if returncode != 0 else ""
        _write_line(log_file, f"=== {tool} finished: exit code {returncode}, {duration:.1f} s ===")

    if returncode != 0:
        logger.error("%s failed with exit code %d", tool, returncode)
        raise SubprocessFailed(tool, returncode, summary, log_path)
    logger.info("%s finished in %.1f s", tool, duration)
    return ToolRun(tool=tool, duration_seconds=duration, log_path=log_path)


def _tool_command(tool: str) -> list[str]:
    """Return the start of the command for `tool`. Unit tests replace this with a fake tool."""
    return [str(find_sumo_binary(tool))]


def _check_workdir(workdir: Path, layout: DataLayout) -> Path:
    """The work folder must exist, be inside the data root and be outside base_network/."""
    path = workdir.resolve()
    if not path.is_dir():
        raise PathNotAllowedError(f"work folder does not exist: {path}")
    if path == layout.root or not path.is_relative_to(layout.root):
        raise PathNotAllowedError(f"work folder must be inside the data root {layout.root}: {path}")
    if path.is_relative_to(layout.base_network_dir().resolve()):
        raise PathNotAllowedError(f"work folder must not be in base_network/ (read-only): {path}")
    return path


def _allowed_roots(workdir: Path, layout: DataLayout) -> tuple[Path, ...]:
    """Folders that argument paths may point into."""
    return (
        workdir,
        layout.base_network_dir().resolve(),
        get_settings().AURIS_CONFIG_DIR.resolve(),
    )


def _path_parts(arg: str) -> list[str]:
    """Return the parts of one argument that could point outside the work folder.

    The tool runs inside the work folder, so a plain name such as
    "routes.rou.xml" always stays there. Only parts with "/", "\\" or ".."
    can leave it. "--option=value" is checked on its value, and SUMO lists
    such as "a.xml,b.xml" are checked part by part.
    """
    value = arg.split("=", 1)[1] if arg.startswith("-") and "=" in arg else arg
    return [part for part in value.split(",") if any(m in part for m in _PATH_MARKERS)]


def _check_arg_paths(arg: str, workdir: Path, roots: tuple[Path, ...]) -> None:
    for part in _path_parts(arg):
        path = (workdir / part).resolve()  # an absolute part replaces workdir
        if not any(path.is_relative_to(root) for root in roots):
            raise PathNotAllowedError(f"path is outside the allowed folders: {part!r}")


def _snapshot(workdir: Path) -> dict[Path, tuple[int, int]]:
    """Return (modification time, size) of every file in the work folder, except logs/."""
    logs = workdir / LOGS_DIRNAME
    state: dict[Path, tuple[int, int]] = {}
    for path in workdir.rglob("*"):
        if path.is_file() and not path.is_relative_to(logs):
            info = path.stat()
            state[path] = (info.st_mtime_ns, info.st_size)
    return state


def _remove_partial_outputs(workdir: Path, before: dict[Path, tuple[int, int]]) -> list[Path]:
    """Delete files that the stopped tool created or changed (HLD §3.6.3). logs/ is kept."""
    removed = []
    for path, state in _snapshot(workdir).items():
        if before.get(path) != state:
            path.unlink(missing_ok=True)
            removed.append(path)
    return removed


def _stop(process: subprocess.Popen) -> None:
    """Ask the process to stop (SIGTERM). Kill it (SIGKILL) if it still runs after the grace time."""
    process.terminate()
    try:
        process.wait(timeout=TERMINATE_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _header(tool: str, args: list[str], job_id: str | None) -> bytes:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    return (
        f"=== {tool} started {now} job={job_id or '-'} ===\n"
        f"=== args: {shlex.join(args)} ===\n"
    ).encode()


def _write_line(log_file, text: str) -> None:
    log_file.write(f"{text}\n".encode())


def _tail(log_path: Path, start: int, count: int) -> str:
    """Return the last `count` non-empty lines that this run wrote to the log file."""
    with log_path.open("rb") as file:
        file.seek(start)
        last = deque((line for line in file if line.strip()), maxlen=count)
    return b"".join(last).decode("utf-8", errors="replace").rstrip()

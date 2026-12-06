"""Unit tests for the safe SUMO adaptor in auris.sumo.cli (SCRUM-24).

A fake tool (tests/fixtures/fake_sumo_tool.py) replaces the real SUMO binary,
so these tests are fast and do not need SUMO. They run on Linux (Docker).
"""

from __future__ import annotations

import logging
import os
import sys
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest

from auris.core.config import get_settings
from auris.storage.layout import DataLayout
from auris.sumo import cli
from auris.sumo.cli import (
    PathNotAllowedError,
    SubprocessFailed,
    SubprocessTimeout,
    SumoToolError,
    ToolNotAllowedError,
    run_tool,
)

FAKE_TOOL = Path(__file__).resolve().parents[2] / "fixtures" / "fake_sumo_tool.py"


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Run the fake tool instead of SUMO. The list holds the name of every tool started."""
    tools_started: list[str] = []

    def fake_command(tool: str) -> list[str]:
        tools_started.append(tool)
        return [sys.executable, str(FAKE_TOOL)]

    monkeypatch.setattr(cli, "_tool_command", fake_command)
    monkeypatch.setattr(cli, "TERMINATE_GRACE_SECONDS", 0.5)
    return tools_started


@pytest.fixture
def job_dir(auris_data_dir: Path) -> Path:
    path = DataLayout(auris_data_dir).job_dir(str(uuid.uuid4()))
    path.mkdir(parents=True)
    return path


@pytest.fixture
def config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    folder = tmp_path / "config"
    (folder / "sumo").mkdir(parents=True)
    monkeypatch.setenv("AURIS_CONFIG_DIR", str(folder))
    get_settings.cache_clear()
    yield folder
    get_settings.cache_clear()


def _process_is_gone(pid_file: Path) -> bool:
    try:
        os.kill(int(pid_file.read_text()), 0)  # signal 0 only checks that the process exists
    except ProcessLookupError:
        return True
    return False


# ------------------------------------------------------------------ normal run


# A successful run returns the tool name and the log file; the tool's output file exists.
def test_success(started: list[str], job_dir: Path) -> None:
    run = run_tool("sumo", ["--write", "out.xml"], job_dir, timeout=10)
    assert run.tool == "sumo"
    assert run.log_path == job_dir / "logs" / "sumo.log"
    assert (job_dir / "out.xml").is_file()
    assert started == ["sumo"]


# ------------------------------------------------------------------ T5 closed tool list


# Only the four SUMO tools are allowed. Nothing is started and no log folder is made.
@pytest.mark.parametrize("tool", ["rm", "randomTrips", "sumo-gui", "SUMO", ""])
def test_tool_not_allowed(started: list[str], job_dir: Path, tool: str) -> None:
    with pytest.raises(ToolNotAllowedError):
        run_tool(tool, [], job_dir, timeout=10)
    assert started == []
    assert not (job_dir / "logs").exists()


# ------------------------------------------------------------------ T3 shell characters


# Shell characters reach the tool as plain text and run no command.
@pytest.mark.parametrize(
    "payload",
    ["; rm -rf keep.txt", "&& touch hacked", "$(touch hacked)", "`touch hacked`", "| touch hacked"],
)
def test_shell_characters_have_no_effect(started: list[str], job_dir: Path, payload: str) -> None:
    (job_dir / "keep.txt").write_text("keep")
    run_tool("duarouter", ["--echo-args", "args.txt", payload], job_dir, timeout=10)
    assert (job_dir / "keep.txt").read_text() == "keep"
    assert not (job_dir / "hacked").exists()
    assert payload in (job_dir / "args.txt").read_text(encoding="utf-8").splitlines()


# ------------------------------------------------------------------ T4 path confinement


# Paths that leave the allowed folders are refused before anything starts.
@pytest.mark.parametrize(
    "arg",
    [
        "../../etc/passwd",
        "/etc/passwd",
        "--output-file=../x.xml",
        "a.xml,../../b.xml",
        "sub/../../escape.xml",
    ],
)
def test_path_outside_is_refused(started: list[str], job_dir: Path, arg: str) -> None:
    with pytest.raises(PathNotAllowedError):
        run_tool("sumo", ["--net-file", arg], job_dir, timeout=10)
    assert started == []


# A file in another job's folder is not allowed either.
def test_other_job_folder_is_refused(started: list[str], job_dir: Path, auris_data_dir: Path) -> None:
    other = DataLayout(auris_data_dir).job_dir(str(uuid.uuid4()))
    with pytest.raises(PathNotAllowedError):
        run_tool("sumo", ["-r", str(other / "routes.rou.xml")], job_dir, timeout=10)


# The work folder, base_network/ and the config folder are allowed.
def test_allowed_folders_are_accepted(
    started: list[str], job_dir: Path, auris_data_dir: Path, config_dir: Path
) -> None:
    base_net = DataLayout(auris_data_dir).base_network_dir() / "base.net.xml"
    run_tool(
        "sumo",
        ["-n", str(base_net), "-c", str(config_dir / "sumo" / "x.cfg"), "--output-file=sub/out.xml"],
        job_dir,
        timeout=10,
    )
    assert started == ["sumo"]


# The work folder must be inside the data root and outside base_network/.
def test_work_folder_outside_data_root_is_refused(
    started: list[str], auris_data_dir: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    with pytest.raises(PathNotAllowedError):
        run_tool("sumo", [], outside, timeout=10)


def test_work_folder_in_base_network_is_refused(started: list[str], auris_data_dir: Path) -> None:
    base_dir = DataLayout(auris_data_dir).base_network_dir()
    base_dir.mkdir()
    with pytest.raises(PathNotAllowedError):
        run_tool("sumo", [], base_dir, timeout=10)


def test_missing_work_folder_is_refused(started: list[str], auris_data_dir: Path) -> None:
    missing = DataLayout(auris_data_dir).job_dir(str(uuid.uuid4()))
    with pytest.raises(PathNotAllowedError):
        run_tool("sumo", [], missing, timeout=10)


# ------------------------------------------------------------------ T2 non-zero exit code


# A failing tool raises SubprocessFailed with its last 20 output lines. It is started once only.
def test_failure_gives_summary(started: list[str], job_dir: Path) -> None:
    with pytest.raises(SubprocessFailed) as info:
        run_tool("duarouter", ["--lines", "30", "--exit", "1"], job_dir, timeout=10)
    error = info.value
    assert isinstance(error, SumoToolError)
    assert error.returncode == 1
    lines = error.summary.splitlines()
    assert len(lines) == 20
    assert lines[0] == "line 11"
    assert lines[-1] == "line 30"
    assert started == ["duarouter"]  # no retry


# ------------------------------------------------------------------ T1 timeout


# After the time limit the tool is stopped, new and changed files are removed,
# unchanged inputs and the log stay.
def test_timeout_stops_tool_and_cleans_up(started: list[str], job_dir: Path) -> None:
    (job_dir / "input.xml").write_text("<input/>")
    (job_dir / "old_output.xml").write_text("<old/>")
    begin = time.monotonic()
    with pytest.raises(SubprocessTimeout) as info:
        run_tool(
            "sumo",
            ["--pid-file", "logs/pid.txt", "--write", "new.xml", "--write", "old_output.xml",
             "--sleep", "30"],
            job_dir,
            timeout=1,
        )
    assert time.monotonic() - begin < 10
    assert isinstance(info.value, SumoToolError)
    assert "Narrow the time range" in str(info.value)
    assert _process_is_gone(job_dir / "logs" / "pid.txt")
    assert not (job_dir / "new.xml").exists()
    assert not (job_dir / "old_output.xml").exists()
    assert (job_dir / "input.xml").read_text() == "<input/>"
    assert "stopped: no result after 1 s" in (job_dir / "logs" / "sumo.log").read_text()


# A tool that ignores SIGTERM is killed with SIGKILL after the grace time.
def test_timeout_kills_tool_that_ignores_sigterm(started: list[str], job_dir: Path) -> None:
    with pytest.raises(SubprocessTimeout):
        run_tool(
            "sumo",
            ["--pid-file", "logs/pid.txt", "--ignore-sigterm", "--sleep", "30"],
            job_dir,
            timeout=1,
        )
    assert _process_is_gone(job_dir / "logs" / "pid.txt")


# ------------------------------------------------------------------ T6 logs and job id


# A second run of the same tool is added to the end of its log file.
def test_log_file_keeps_every_run(started: list[str], job_dir: Path) -> None:
    run_tool("duarouter", ["--lines", "2"], job_dir, timeout=10)
    run_tool("duarouter", ["--lines", "2"], job_dir, timeout=10)
    text = (job_dir / "logs" / "duarouter.log").read_text(encoding="utf-8")
    assert text.count("=== duarouter started") == 2
    assert text.count("line 2") == 2


# Every status line of the adaptor carries the job id.
def test_status_lines_carry_job_id(
    started: list[str], job_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=cli.LOGGER_NAME)
    run_tool("sumo", [], job_dir, timeout=10, job_id=job_dir.name)
    records = [r for r in caplog.records if r.name == cli.LOGGER_NAME]
    assert records
    assert all(r.job_id == job_dir.name for r in records)

"""Unit tests for the SUMO tool wrappers in auris.sumo.tools (SCRUM-24).

run_tool() is replaced by a recorder, so no process is started.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from auris.core.config import get_settings
from auris.sumo import tools
from auris.sumo.cli import ToolRun
from auris.sumo.tools import SumoConfigError

CONFIG_FILES = {"od2trips": "od2trips.od2tcfg", "duarouter": "duarouter.duarcfg"}


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """Record every run_tool() call instead of starting a process."""
    recorded: list[dict] = []

    def fake_run_tool(tool, args, workdir, timeout=None, job_id=None):
        recorded.append({"tool": tool, "args": list(args), "timeout": timeout, "job_id": job_id})
        return ToolRun(tool=tool, duration_seconds=0.0, log_path=Path(workdir) / "logs" / f"{tool}.log")

    monkeypatch.setattr(tools, "run_tool", fake_run_tool)
    return recorded


@pytest.fixture
def config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A temporary config folder whose default config files are filled in."""
    folder = tmp_path / "config"
    (folder / "sumo").mkdir(parents=True)
    for name in CONFIG_FILES.values():
        (folder / "sumo" / name).write_text("<configuration/>\n")
    monkeypatch.setenv("AURIS_CONFIG_DIR", str(folder))
    monkeypatch.delenv("SIMULATION_TIMEOUT_SECONDS", raising=False)
    get_settings.cache_clear()
    yield folder
    get_settings.cache_clear()


@pytest.fixture
def sumocfg(tmp_path: Path) -> Path:
    path = tmp_path / "sumo.sumocfg"
    path.write_text("<configuration/>\n")
    return path


# The default config file comes first, then the extra arguments.
@pytest.mark.parametrize("tool", ["od2trips", "duarouter"])
def test_default_config_is_added(calls, config_dir: Path, tmp_path: Path, tool: str) -> None:
    getattr(tools, tool)(tmp_path, ["--seed", "42"], job_id="job")
    expected = ["-c", str(config_dir / "sumo" / CONFIG_FILES[tool]), "--seed", "42"]
    assert calls == [{"tool": tool, "args": expected, "timeout": calls[0]["timeout"], "job_id": "job"}]


# config=None runs the tool with the arguments only.
@pytest.mark.parametrize("tool", ["netconvert", "od2trips", "duarouter"])
def test_config_none(calls, config_dir: Path, tmp_path: Path, tool: str) -> None:
    getattr(tools, tool)(tmp_path, ["--seed", "42"], config=None)
    assert calls[0]["args"] == ["--seed", "42"]


# netconvert has no default config file (netconvert.netccfg is only for the base network).
def test_netconvert_has_no_default_config(calls, config_dir: Path, tmp_path: Path) -> None:
    tools.netconvert(tmp_path, ["--sumo-net-file", "in.net.xml"])
    assert calls[0]["args"] == ["--sumo-net-file", "in.net.xml"]


# A relative config path is read from the work folder.
def test_sumo_uses_job_config(calls, config_dir: Path, tmp_path: Path, sumocfg: Path) -> None:
    tools.sumo(tmp_path, "sumo.sumocfg")
    assert calls[0]["args"] == ["-c", str(sumocfg)]


# Missing or empty config files are refused before any tool starts.
@pytest.mark.parametrize("content", ["", "   \n"])
def test_empty_default_config_is_refused(calls, config_dir: Path, tmp_path: Path, content: str) -> None:
    (config_dir / "sumo" / "duarouter.duarcfg").write_text(content)
    with pytest.raises(SumoConfigError, match="empty"):
        tools.duarouter(tmp_path)
    assert calls == []


def test_missing_config_is_refused(calls, config_dir: Path, tmp_path: Path) -> None:
    with pytest.raises(SumoConfigError, match="not found"):
        tools.sumo(tmp_path, "missing.sumocfg")
    assert calls == []


# Default limits: netconvert and od2trips 60 s; duarouter and sumo SIMULATION_TIMEOUT_SECONDS.
def test_default_timeouts(calls, config_dir: Path, tmp_path: Path, sumocfg: Path) -> None:
    tools.netconvert(tmp_path)
    tools.od2trips(tmp_path)
    tools.duarouter(tmp_path)
    tools.sumo(tmp_path, sumocfg)
    assert [c["timeout"] for c in calls] == [60, 60, 180, 180]


# A new value in .env changes the limit of duarouter and sumo without a code change.
def test_simulation_timeout_from_env(
    calls, config_dir: Path, tmp_path: Path, sumocfg: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SIMULATION_TIMEOUT_SECONDS", "300")
    get_settings.cache_clear()
    tools.duarouter(tmp_path)
    tools.sumo(tmp_path, sumocfg)
    assert [c["timeout"] for c in calls] == [300, 300]


# An explicit timeout (for example the remaining job time) wins over the default.
def test_explicit_timeout(calls, config_dir: Path, tmp_path: Path, sumocfg: Path) -> None:
    tools.sumo(tmp_path, sumocfg, timeout=42)
    assert calls[0]["timeout"] == 42

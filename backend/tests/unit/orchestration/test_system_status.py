"""Unit tests for cold-start and runtime readiness checks in auris.orchestration.system_status (SCRUM-31)."""

from __future__ import annotations

import json
import socket
import threading
from pathlib import Path

import pytest

from auris.network.bootstrap import sha256_of
from auris.orchestration.system_status import (
    DEFAULT_DEMAND_WINDOW,
    REQUIRED_DEMAND_FILES,
    check_system_status,
    inspect_base_network,
    inspect_demand,
    inspect_disk_low,
    inspect_queue,
)
from auris.storage.layout import DataLayout

REPO_ROOT = Path(__file__).resolve().parents[4]
COMMITTED_DATA_DIR = REPO_ROOT / "auris-data"


def test_committed_base_network_is_ok() -> None:
    layout = DataLayout(COMMITTED_DATA_DIR)
    check = inspect_base_network(layout)
    assert check.status == "ok"
    assert check.sha256 == sha256_of(COMMITTED_DATA_DIR / "base_network" / "base.net.xml")
    assert check.detail is None


@pytest.mark.parametrize("present_file", ["none", "only_net", "only_manifest"])
def test_inspect_base_network_reports_missing_when_files_absent(
    auris_data_dir: Path,
    present_file: str,
) -> None:
    layout = DataLayout(auris_data_dir)
    base_dir = layout.base_network_dir()
    base_dir.mkdir(parents=True)

    if present_file == "only_net":
        (base_dir / "base.net.xml").write_bytes(b"<net/>\n")
    elif present_file == "only_manifest":
        (base_dir / "manifest.json").write_text("{}", encoding="utf-8")

    check = inspect_base_network(layout)
    assert check.status == "missing"
    assert check.sha256 is None


def test_inspect_base_network_reports_corrupt_on_malformed_manifest(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    base_dir = layout.base_network_dir()
    base_dir.mkdir(parents=True)

    (base_dir / "base.net.xml").write_bytes(b"<net/>\n")
    (base_dir / "manifest.json").write_text("{not-json", encoding="utf-8")

    check = inspect_base_network(layout)
    assert check.status == "corrupt"


def test_inspect_base_network_reports_corrupt_on_sha256_mismatch(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    base_dir = layout.base_network_dir()
    base_dir.mkdir(parents=True)

    (base_dir / "base.net.xml").write_bytes(b"<net><edge id='tampered'/></net>\n")
    (base_dir / "manifest.json").write_text(
        json.dumps({"base_network": {"file": "base.net.xml", "sha256": "0" * 64}}),
        encoding="utf-8",
    )

    check = inspect_base_network(layout)
    assert check.status == "corrupt"
    assert check.detail is not None and "SHA-256" in check.detail


def test_inspect_demand_checks_required_artifacts(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    assert inspect_demand(layout) == {DEFAULT_DEMAND_WINDOW: "missing"}

    demand_dir = layout.demand_dir()
    demand_dir.mkdir(parents=True)
    # Temp files, hidden files and sources/ folder must be ignored
    (demand_dir / "sources").mkdir()
    (demand_dir / ".partial.tmp").mkdir()

    # Partial files -> still missing
    (demand_dir / "od_matrix.json").write_text("{}", encoding="utf-8")
    assert inspect_demand(layout) == {DEFAULT_DEMAND_WINDOW: "missing"}

    # All 3 required files non-empty -> ok
    for fname in REQUIRED_DEMAND_FILES:
        (demand_dir / fname).write_text("<ok/>\n", encoding="utf-8")
    assert inspect_demand(layout) == {DEFAULT_DEMAND_WINDOW: "ok"}


def test_inspect_queue_handles_reachable_and_unreachable_broker() -> None:
    assert inspect_queue("redis://127.0.0.1:1/0", timeout=0.05) == "down"

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    _, port = server.getsockname()

    def _serve_once() -> None:
        conn, _ = server.accept()
        with conn:
            _ = conn.recv(64)
            conn.sendall(b"+PONG\r\n")
        server.close()

    t = threading.Thread(target=_serve_once, daemon=True)
    t.start()
    assert inspect_queue(f"redis://127.0.0.1:{port}/0", timeout=0.5) == "ok"
    t.join(timeout=1.0)


def test_check_system_status_combines_fields(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    status = check_system_status(layout, broker_url="redis://127.0.0.1:1/0")
    assert status.base_network == "missing"
    assert status.demand == {DEFAULT_DEMAND_WINDOW: "missing"}
    assert status.queue == "down"
    assert status.breaker_open is False
    assert isinstance(status.disk_low, bool)
    assert inspect_disk_low(layout, min_free_bytes=1) is False

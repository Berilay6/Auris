"""Cold-start and runtime system readiness checks (SCRUM-31; HLD §3.7.1, §3.7.3).

Follows the HLD cold-start principle ("fail clearly rather than run with missing or corrupt data")
without crashing the API process itself, so `GET /api/system/status` can guide the UI into the
required setup state (`SCRUM-37`).
"""

from __future__ import annotations

import json
import re
import shutil
import socket
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from auris.core.config import get_settings
from auris.domain.network import BASE_NETWORK_FILE
from auris.network.bootstrap import MANIFEST_FILENAME, sha256_of
from auris.storage.layout import DataLayout

BaseNetworkState = Literal["ok", "missing", "corrupt"]
DemandState = Literal["ok", "missing"]
QueueState = Literal["ok", "down"]

DEFAULT_DEMAND_WINDOW = "07:00-09:00"
REQUIRED_DEMAND_FILES = ("od_matrix.json", "trips.xml", "routes.rou.xml")
MIN_FREE_DISK_BYTES = 100 * 1024 * 1024  # 100 MiB warning threshold

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class BaseNetworkCheck:
    status: BaseNetworkState
    net_path: Path
    manifest_path: Path
    sha256: str | None = None
    detail: str | None = None


@dataclass(frozen=True)
class SystemStatus:
    base_network: BaseNetworkState
    demand: dict[str, DemandState]
    queue: QueueState
    breaker_open: bool
    disk_low: bool


def inspect_base_network(layout: DataLayout) -> BaseNetworkCheck:
    """Verify `base.net.xml` existence and SHA-256 match against `manifest.json` (HLD MK2, TH3)."""
    base_dir = layout.base_network_dir()
    net_path = base_dir / BASE_NETWORK_FILE
    manifest_path = base_dir / MANIFEST_FILENAME

    missing: list[str] = []
    if not net_path.is_file():
        missing.append(BASE_NETWORK_FILE)
    if not manifest_path.is_file():
        missing.append(MANIFEST_FILENAME)
    if missing:
        return BaseNetworkCheck(
            status="missing",
            net_path=net_path,
            manifest_path=manifest_path,
            detail=f"Missing required base network file(s): {', '.join(missing)}",
        )

    try:
        if net_path.stat().st_size == 0:
            return BaseNetworkCheck(
                status="corrupt",
                net_path=net_path,
                manifest_path=manifest_path,
                detail="base.net.xml is empty (0 bytes).",
            )
        raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return BaseNetworkCheck(
            status="corrupt",
            net_path=net_path,
            manifest_path=manifest_path,
            detail=f"manifest.json could not be parsed: {type(exc).__name__}",
        )

    if not isinstance(raw_manifest, dict):
        return BaseNetworkCheck(
            status="corrupt",
            net_path=net_path,
            manifest_path=manifest_path,
            detail="manifest.json root must be a JSON object.",
        )

    base_entry = raw_manifest.get("base_network")
    expected_sha = base_entry.get("sha256") if isinstance(base_entry, dict) else None
    if not isinstance(expected_sha, str) or not _SHA256_RE.match(expected_sha):
        return BaseNetworkCheck(
            status="corrupt",
            net_path=net_path,
            manifest_path=manifest_path,
            detail="manifest.json is missing a valid 64-character base_network.sha256 digest.",
        )

    try:
        actual_sha = sha256_of(net_path)
    except OSError as exc:
        return BaseNetworkCheck(
            status="corrupt",
            net_path=net_path,
            manifest_path=manifest_path,
            detail=f"base.net.xml could not be read: {type(exc).__name__}",
        )

    if actual_sha != expected_sha:
        return BaseNetworkCheck(
            status="corrupt",
            net_path=net_path,
            manifest_path=manifest_path,
            detail="base.net.xml SHA-256 digest does not match manifest.json.",
        )

    return BaseNetworkCheck(
        status="ok",
        net_path=net_path,
        manifest_path=manifest_path,
        sha256=actual_sha,
    )


def _has_demand_files(folder: Path) -> bool:
    if not folder.is_dir():
        return False
    for name in REQUIRED_DEMAND_FILES:
        f = folder / name
        if not f.is_file() or f.stat().st_size == 0:
            return False
    return True


def inspect_demand(layout: DataLayout) -> dict[str, DemandState]:
    """Check presence of prepared demand artifacts (`od_matrix.json`, `trips.xml`, `routes.rou.xml`)."""
    demand_dir = layout.demand_dir()
    default_ready = _has_demand_files(demand_dir) or _has_demand_files(demand_dir / DEFAULT_DEMAND_WINDOW)
    result: dict[str, DemandState] = {
        DEFAULT_DEMAND_WINDOW: "ok" if default_ready else "missing",
    }

    if demand_dir.is_dir():
        for entry in sorted(demand_dir.iterdir(), key=lambda p: p.name):
            # Ignore atomic write temp files, hidden files, and raw source downloads (`sources/`)
            if entry.name.startswith(".") or entry.name.endswith(".tmp") or entry.name == "sources":
                continue
            if entry.is_dir() and entry.name not in result:
                result[entry.name] = "ok" if _has_demand_files(entry) else "missing"

    return result


def inspect_queue(broker_url: str, *, timeout: float = 0.2) -> QueueState:
    """Perform a fast, bounded Redis/Valkey RESP PING against `broker_url`."""
    parsed = urlparse(broker_url)
    host = parsed.hostname
    port = parsed.port or 6379
    if not host:
        return "down"

    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(b"*1\r\n$4\r\nPING\r\n")
            reply = sock.recv(64)
            if reply.startswith((b"+PONG", b"-NOAUTH")):
                return "ok"
    except OSError:
        return "down"
    return "down"


def inspect_disk_low(layout: DataLayout, *, min_free_bytes: int = MIN_FREE_DISK_BYTES) -> bool:
    """Return True if free disk space on the data volume is below `min_free_bytes`."""
    probe = layout.root
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    try:
        return shutil.disk_usage(probe).free < min_free_bytes
    except OSError:
        return False


def check_system_status(
    layout: DataLayout,
    *,
    broker_url: str | None = None,
    breaker_open: bool = False,
) -> SystemStatus:
    """Evaluate all HLD §3.7.1 / SCRUM-29 readiness indicators."""
    base_check = inspect_base_network(layout)
    resolved_broker = broker_url if broker_url is not None else get_settings().CELERY_BROKER_URL
    return SystemStatus(
        base_network=base_check.status,
        demand=inspect_demand(layout),
        queue=inspect_queue(resolved_broker),
        breaker_open=breaker_open,
        disk_low=inspect_disk_low(layout),
    )

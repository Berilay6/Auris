"""Per-scenario working network copy manager (SCRUM-32; HLD MK2, §3.2.3, §3.4.4, §3.5.2, §3.6.3).

Implements the `AğKopyalama` boundary:
  * `base_network/base.net.xml` is strictly read-only (MK2, R5). This module contains no write path
    into `base_network/` and rejects any target outside `scenarios/<scenario_id>/`.
  * Every `create_working_copy()` call reads `base.net.xml` fresh, verifies its SHA-256 digest
    against `base_network/manifest.json` (TH3), atomically writes `scenarios/<id>/modified.net.xml`,
    and records the source base-network SHA-256 in `scenarios/<id>/modified.net.xml.meta.json`.
  * Regenerating from scratch on each run guarantees idempotence (§3.6.3): prior edits never
    accumulate, and identical inputs always yield byte-identical networks.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from pathlib import Path

from pydantic import Field

from auris.domain.base import DomainModel, Sha256Hex, UtcDatetime, UuidStr, utc_now
from auris.domain.intervention import Intervention
from auris.domain.network import BASE_NETWORK_FILE
from auris.network.bootstrap import MANIFEST_FILENAME
from auris.storage.atomic import atomic_write_bytes, atomic_write_json
from auris.storage.layout import DataLayout

MODIFIED_NETWORK_FILE = "modified.net.xml"
MODIFIED_NETWORK_META_FILE = "modified.net.xml.meta.json"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class BaseNetworkUnavailableError(RuntimeError):
    """Raised when `base.net.xml` or `manifest.json` cannot be used to build a working copy."""


class BaseNetworkMissingError(BaseNetworkUnavailableError):
    """Raised when `base.net.xml` or `manifest.json` does not exist."""


class BaseNetworkCorruptError(BaseNetworkUnavailableError):
    """Raised when `base.net.xml` is empty or fails SHA-256 verification against `manifest.json`."""


class WorkingCopyMeta(DomainModel):
    """Provenance record stored beside `scenarios/<id>/modified.net.xml` (HLD TH3, TH6)."""

    file_name: str = MODIFIED_NETWORK_FILE
    sha256: Sha256Hex
    base_network_file: str = BASE_NETWORK_FILE
    base_network_sha256: Sha256Hex
    intervention_ids: list[UuidStr] = Field(default_factory=list)
    created_at: UtcDatetime


def _assert_writable_scenario_target(layout: DataLayout, target: Path) -> None:
    """Enforce HLD §3.5.2: AS3 writes exclusively inside `scenarios/<id>/`, never `base_network/`."""
    resolved = target.resolve()
    base_dir = layout.base_network_dir().resolve()
    if resolved == base_dir or base_dir in resolved.parents:
        raise PermissionError(f"Refusing to write inside immutable base_network/: {resolved}")

    scenarios_root = (layout.root / "scenarios").resolve()
    if scenarios_root not in resolved.parents:
        raise PermissionError(f"Working copy writes must stay under {scenarios_root}, got: {resolved}")


def _read_verified_base_network(layout: DataLayout) -> tuple[bytes, str]:
    """Read `base.net.xml` once and verify its SHA-256 digest against `manifest.json`."""
    base_dir = layout.base_network_dir()
    net_path = base_dir / BASE_NETWORK_FILE
    manifest_path = base_dir / MANIFEST_FILENAME

    missing: list[str] = []
    if not net_path.is_file():
        missing.append(BASE_NETWORK_FILE)
    if not manifest_path.is_file():
        missing.append(MANIFEST_FILENAME)
    if missing:
        raise BaseNetworkMissingError(f"Missing required base network file(s): {', '.join(missing)}")

    try:
        raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BaseNetworkCorruptError(f"manifest.json could not be parsed: {type(exc).__name__}") from exc

    if not isinstance(raw_manifest, dict):
        raise BaseNetworkCorruptError("manifest.json root must be a JSON object.")

    base_entry = raw_manifest.get("base_network")
    expected_sha = base_entry.get("sha256") if isinstance(base_entry, dict) else None
    if not isinstance(expected_sha, str) or not _SHA256_RE.match(expected_sha):
        raise BaseNetworkCorruptError("manifest.json is missing a valid 64-character base_network.sha256.")

    try:
        base_bytes = net_path.read_bytes()
    except OSError as exc:
        raise BaseNetworkCorruptError(f"base.net.xml could not be read: {type(exc).__name__}") from exc

    if not base_bytes:
        raise BaseNetworkCorruptError("base.net.xml is empty (0 bytes).")

    actual_sha = hashlib.sha256(base_bytes).hexdigest()
    if actual_sha != expected_sha:
        raise BaseNetworkCorruptError(
            f"base.net.xml SHA-256 mismatch (expected {expected_sha[:12]}…, got {actual_sha[:12]}…)."
        )

    return base_bytes, actual_sha


class CopyManager:
    """Creates, inspects, and deletes per-scenario working network copies under `scenarios/<id>/`."""

    def __init__(self, layout: DataLayout | None = None) -> None:
        self._layout = layout if layout is not None else DataLayout.from_env()

    @property
    def layout(self) -> DataLayout:
        return self._layout

    def working_copy_path(self, scenario_id: str) -> Path:
        """Return `<data_root>/scenarios/<scenario_id>/modified.net.xml` after validating the UUID."""
        return self._layout.scenario_dir(scenario_id) / MODIFIED_NETWORK_FILE

    def working_copy_meta_path(self, scenario_id: str) -> Path:
        """Return `<data_root>/scenarios/<scenario_id>/modified.net.xml.meta.json`."""
        return self._layout.scenario_dir(scenario_id) / MODIFIED_NETWORK_META_FILE

    def create_working_copy(
        self,
        scenario_id: str,
        *,
        interventions: Sequence[Intervention] = (),
    ) -> Path:
        """Create a fresh atomic copy of `base.net.xml` at `scenarios/<id>/modified.net.xml`."""
        copy_path = self.working_copy_path(scenario_id)
        meta_path = self.working_copy_meta_path(scenario_id)
        _assert_writable_scenario_target(self._layout, copy_path)
        _assert_writable_scenario_target(self._layout, meta_path)

        if interventions:
            raise NotImplementedError(
                "Applying interventions on a working copy will be wired in S3; "
                "pass an empty intervention sequence in S2."
            )

        base_bytes, base_sha256 = _read_verified_base_network(self._layout)

        atomic_write_bytes(copy_path, base_bytes)
        meta = WorkingCopyMeta(
            file_name=MODIFIED_NETWORK_FILE,
            sha256=base_sha256,
            base_network_file=BASE_NETWORK_FILE,
            base_network_sha256=base_sha256,
            intervention_ids=[],
            created_at=utc_now(),
        )
        atomic_write_json(meta_path, meta.to_json_dict())
        return copy_path

    def read_working_copy_meta(self, scenario_id: str) -> WorkingCopyMeta:
        """Load and validate `scenarios/<id>/modified.net.xml.meta.json`."""
        meta_path = self.working_copy_meta_path(scenario_id)
        if not meta_path.is_file():
            raise FileNotFoundError(f"Working copy metadata not found: {meta_path}")
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
        return WorkingCopyMeta.model_validate(raw)

    def delete_working_copy(self, scenario_id: str) -> bool:
        """Delete `modified.net.xml` and its `.meta.json` for `scenario_id`.

        Leaves `scenario.json` untouched if present; removes the scenario directory only when it
        becomes completely empty. Returns True if any working-copy file existed and was removed.
        """
        scenario_dir = self._layout.scenario_dir(scenario_id)
        copy_path = scenario_dir / MODIFIED_NETWORK_FILE
        meta_path = scenario_dir / MODIFIED_NETWORK_META_FILE
        _assert_writable_scenario_target(self._layout, copy_path)
        _assert_writable_scenario_target(self._layout, meta_path)

        removed = False
        for target in (copy_path, meta_path):
            if target.is_file():
                target.unlink()
                removed = True

        if scenario_dir.is_dir() and not any(scenario_dir.iterdir()):
            scenario_dir.rmdir()

        return removed


def create_working_copy(
    scenario_id: str,
    *,
    layout: DataLayout | None = None,
    interventions: Sequence[Intervention] = (),
) -> Path:
    """Create a fresh working copy at `scenarios/<scenario_id>/modified.net.xml`."""
    return CopyManager(layout).create_working_copy(scenario_id, interventions=interventions)


def delete_working_copy(
    scenario_id: str,
    *,
    layout: DataLayout | None = None,
) -> bool:
    """Delete the working copy and its metadata for `scenario_id`."""
    return CopyManager(layout).delete_working_copy(scenario_id)

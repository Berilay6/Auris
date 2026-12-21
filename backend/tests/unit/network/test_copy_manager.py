"""Unit tests for auris.network.copy_manager (SCRUM-32; HLD MK2, R5, TH3)."""

from __future__ import annotations

import json
import os
import shutil
import stat
import uuid
from pathlib import Path

import pytest
import yaml

from auris.core.config import get_settings
from auris.domain.intervention import Intervention, InterventionType, LaneChangeParams, get_limits
from auris.network import copy_manager as cm_mod
from auris.network.bootstrap import sha256_of
from auris.network.copy_manager import (
    MODIFIED_NETWORK_FILE,
    MODIFIED_NETWORK_META_FILE,
    BaseNetworkCorruptError,
    BaseNetworkMissingError,
    CopyManager,
    _assert_writable_scenario_target,
    create_working_copy,
    delete_working_copy,
)
from auris.storage.layout import DataLayout, InvalidIdError

REPO_ROOT = Path(__file__).resolve().parents[4]
COMMITTED_BASE_DIR = REPO_ROOT / "auris-data" / "base_network"
DOCKER_COMPOSE_YML = REPO_ROOT / "docker-compose.yml"


@pytest.fixture
def seeded_layout(auris_data_dir: Path) -> DataLayout:
    """Provide a temporary `DataLayout` seeded with a copy of the committed `base_network/`."""
    layout = DataLayout(auris_data_dir)
    dst_base = layout.base_network_dir()
    dst_base.mkdir(parents=True, exist_ok=True)
    for fname in ("base.net.xml", "manifest.json"):
        shutil.copy2(COMMITTED_BASE_DIR / fname, dst_base / fname)
    return layout


def _new_id() -> str:
    return str(uuid.uuid4())


# --------------------------------------------------------------------------- R5 / TH3 immutability


def test_r5_base_network_sha256_unchanged_after_copy_mutation_and_delete(
    seeded_layout: DataLayout,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base_dir = seeded_layout.base_network_dir()
    base_net = base_dir / "base.net.xml"
    manifest = json.loads((base_dir / "manifest.json").read_text(encoding="utf-8"))
    expected_sha = manifest["base_network"]["sha256"]
    assert sha256_of(base_net) == expected_sha

    # Record every atomic write target to prove zero writes ever target base_network/
    written_paths: list[Path] = []
    real_write_bytes = cm_mod.atomic_write_bytes
    real_write_json = cm_mod.atomic_write_json

    def tracked_write_bytes(path: Path | str, data: bytes) -> None:
        written_paths.append(Path(path).resolve())
        real_write_bytes(path, data)

    def tracked_write_json(path: Path | str, obj: object) -> None:
        written_paths.append(Path(path).resolve())
        real_write_json(path, obj)

    monkeypatch.setattr(cm_mod, "atomic_write_bytes", tracked_write_bytes)
    monkeypatch.setattr(cm_mod, "atomic_write_json", tracked_write_json)

    # Mark base.net.xml read-only on disk before exercising CopyManager
    os.chmod(base_net, stat.S_IREAD)
    try:
        sid = _new_id()
        mgr = CopyManager(seeded_layout)
        copy_path = mgr.create_working_copy(sid)
        assert copy_path == seeded_layout.scenario_dir(sid) / MODIFIED_NETWORK_FILE
        assert copy_path.is_file()

        # Simulate heavy scenario edits on the working copy
        mutated = copy_path.read_text(encoding="utf-8").replace('speed="11.18"', 'speed="8.33"', 3)
        copy_path.write_text(mutated, encoding="utf-8")
        assert sha256_of(copy_path) != expected_sha

        # Base network SHA-256 is completely untouched (R5 / TH3)
        assert sha256_of(base_net) == expected_sha

        # Deleting the working copy also leaves base_network/ untouched
        assert mgr.delete_working_copy(sid) is True
        assert not copy_path.exists()
        assert sha256_of(base_net) == expected_sha
    finally:
        os.chmod(base_net, stat.S_IREAD | stat.S_IWRITE)

    resolved_base_dir = base_dir.resolve()
    assert written_paths, "Expected atomic writes to scenarios/<id>/"
    for wp in written_paths:
        assert resolved_base_dir not in wp.parents and wp != resolved_base_dir


def test_write_guard_rejects_base_network_and_non_scenario_paths(seeded_layout: DataLayout) -> None:
    with pytest.raises(PermissionError, match="base_network"):
        _assert_writable_scenario_target(seeded_layout, seeded_layout.base_network_dir() / "base.net.xml")
    with pytest.raises(PermissionError, match="scenarios"):
        _assert_writable_scenario_target(seeded_layout, seeded_layout.demand_dir() / "modified.net.xml")


# --------------------------------------------------------------------------- scenario isolation


def test_two_scenarios_have_isolated_working_copies(seeded_layout: DataLayout) -> None:
    sid_a = _new_id()
    sid_b = _new_id()

    path_a = create_working_copy(sid_a, layout=seeded_layout)
    path_b = create_working_copy(sid_b, layout=seeded_layout)
    assert path_a != path_b

    original_b_bytes = path_b.read_bytes()
    original_b_mtime = path_b.stat().st_mtime_ns

    # Mutate scenario A's copy and then delete scenario A
    path_a.write_bytes(b"<net><!-- scenario A modified --></net>\n")
    assert path_b.read_bytes() == original_b_bytes

    assert delete_working_copy(sid_a, layout=seeded_layout) is True
    assert not path_a.exists()
    assert path_b.is_file()
    assert path_b.read_bytes() == original_b_bytes
    assert path_b.stat().st_mtime_ns == original_b_mtime


# --------------------------------------------------------------------------- idempotence & metadata


def test_same_scenario_regenerates_byte_identical_copy_fresh_from_base(
    seeded_layout: DataLayout,
) -> None:
    sid = _new_id()
    mgr = CopyManager(seeded_layout)
    base_bytes = (seeded_layout.base_network_dir() / "base.net.xml").read_bytes()

    copy_path_1 = mgr.create_working_copy(sid)
    bytes_1 = copy_path_1.read_bytes()
    assert bytes_1 == base_bytes

    # Second run without edits -> byte-for-byte identical
    copy_path_2 = mgr.create_working_copy(sid)
    bytes_2 = copy_path_2.read_bytes()
    assert bytes_1 == bytes_2

    # Dirty the working copy, then re-run -> prior edits do not accumulate (HLD §3.6.3)
    copy_path_2.write_bytes(b"<net><!-- stale edit --></net>\n")
    copy_path_3 = mgr.create_working_copy(sid)
    assert copy_path_3.read_bytes() == base_bytes

    # No atomic temp files left behind
    scenario_files = sorted(p.name for p in seeded_layout.scenario_dir(sid).iterdir())
    assert scenario_files == [MODIFIED_NETWORK_FILE, MODIFIED_NETWORK_META_FILE]


def test_working_copy_records_manifest_sha256_and_delete_preserves_scenario_json(
    seeded_layout: DataLayout,
) -> None:
    sid = _new_id()
    mgr = CopyManager(seeded_layout)
    scenario_dir = seeded_layout.scenario_dir(sid)
    scenario_dir.mkdir(parents=True)
    scenario_json = scenario_dir / "scenario.json"
    scenario_json.write_text('{"name": "Test"}\n', encoding="utf-8")

    copy_path = mgr.create_working_copy(sid)
    meta = mgr.read_working_copy_meta(sid)
    manifest = json.loads((seeded_layout.base_network_dir() / "manifest.json").read_text(encoding="utf-8"))

    assert meta.base_network_sha256 == manifest["base_network"]["sha256"]
    assert meta.sha256 == sha256_of(copy_path)
    assert meta.base_network_file == "base.net.xml"
    assert meta.file_name == MODIFIED_NETWORK_FILE
    assert meta.intervention_ids == []

    # Deleting the working copy removes modified.net.xml + meta, leaving scenario.json intact
    assert mgr.delete_working_copy(sid) is True
    assert not copy_path.exists()
    assert not mgr.working_copy_meta_path(sid).exists()
    assert scenario_json.is_file()
    assert mgr.delete_working_copy(sid) is False


# --------------------------------------------------------------------------- error & security checks


@pytest.mark.parametrize("bad_id", ["", "../escape", "not-a-uuid", "3F2A9C1E-7B4D-4E2A-9F1C-0D8E6A5B4C3D"])
def test_invalid_scenario_id_raises_and_writes_nothing(
    seeded_layout: DataLayout,
    bad_id: str,
) -> None:
    with pytest.raises(InvalidIdError):
        create_working_copy(bad_id, layout=seeded_layout)
    scenarios_dir = seeded_layout.root / "scenarios"
    assert not scenarios_dir.exists() or list(scenarios_dir.iterdir()) == []


def test_missing_base_network_raises_and_writes_nothing(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    sid = _new_id()
    with pytest.raises(BaseNetworkMissingError):
        create_working_copy(sid, layout=layout)
    assert not layout.scenario_dir(sid).exists()


def test_corrupt_base_network_raises_and_writes_nothing(seeded_layout: DataLayout) -> None:
    (seeded_layout.base_network_dir() / "base.net.xml").write_bytes(b"<net><!-- tampered --></net>\n")
    sid = _new_id()
    with pytest.raises(BaseNetworkCorruptError):
        create_working_copy(sid, layout=seeded_layout)
    assert not seeded_layout.scenario_dir(sid).exists()


def test_non_empty_interventions_fail_clearly_until_s3(
    seeded_layout: DataLayout,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AURIS_CONFIG_DIR", str(REPO_ROOT / "config"))
    get_settings.cache_clear()
    get_limits.cache_clear()
    try:
        item = Intervention(
            intervention_id=_new_id(),
            target_element_id="375165665",
            intervention_type=InterventionType.LANE_CLOSURE_OR_ADDITION,
            params=LaneChangeParams(lane_count=2),
        )
        sid = _new_id()
        with pytest.raises(NotImplementedError):
            create_working_copy(sid, layout=seeded_layout, interventions=[item])
        assert not seeded_layout.scenario_dir(sid).exists()
    finally:
        get_settings.cache_clear()
        get_limits.cache_clear()


def test_read_only_base_network_dir_allows_working_copy_and_blocks_base_writes(
    seeded_layout: DataLayout,
) -> None:
    """Verify CopyManager works when `base_network/` is read-only (as mounted in `auris-worker`, MK2/R5)."""
    base_dir = seeded_layout.base_network_dir()
    base_net = base_dir / "base.net.xml"
    os.chmod(base_net, stat.S_IREAD)
    os.chmod(base_dir, stat.S_IREAD | stat.S_IXUSR)
    try:
        # Direct write attempt inside read-only base_network/ is rejected by OS/guard
        with pytest.raises((PermissionError, OSError)):
            (base_dir / "probe.tmp").write_text("x", encoding="utf-8")

        # CopyManager reads base_network/ and writes only under scenarios/<id>/
        sid = _new_id()
        copy_path = create_working_copy(sid, layout=seeded_layout)
        assert copy_path.is_file()
    finally:
        os.chmod(base_dir, stat.S_IRWXU)
        os.chmod(base_net, stat.S_IREAD | stat.S_IWRITE)

    if DOCKER_COMPOSE_YML.is_file():
        compose = yaml.safe_load(DOCKER_COMPOSE_YML.read_text(encoding="utf-8"))
        worker = compose["services"]["auris-worker"]
        assert worker.get("read_only") is True
        volumes = [str(v) for v in worker.get("volumes", [])]
        assert any(v.endswith("/base_network:/data/base_network:ro") for v in volumes)

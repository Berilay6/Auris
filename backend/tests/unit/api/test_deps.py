"""Unit tests for FastAPI dependency providers in auris.api.deps (SCRUM-31)."""

from __future__ import annotations

from pathlib import Path

from auris.api.deps import get_data_layout


def test_get_data_layout_uses_auris_data_dir_env(auris_data_dir: Path) -> None:
    layout = get_data_layout()
    assert layout.root == auris_data_dir.resolve()

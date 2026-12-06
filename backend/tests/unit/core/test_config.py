"""Unit tests for auris.core.config (SCRUM-24)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from auris.core.config import Settings


# Without the environment variable, the run time limit is 180 s (HLD TH4).
def test_simulation_timeout_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SIMULATION_TIMEOUT_SECONDS", raising=False)
    assert Settings().SIMULATION_TIMEOUT_SECONDS == 180


# The limit can be changed in .env without a code change.
def test_simulation_timeout_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SIMULATION_TIMEOUT_SECONDS", "300")
    assert Settings().SIMULATION_TIMEOUT_SECONDS == 300


# Zero, negative and non-numeric values are refused at start-up.
@pytest.mark.parametrize("value", ["0", "-5", "abc"])
def test_simulation_timeout_invalid(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("SIMULATION_TIMEOUT_SECONDS", value)
    with pytest.raises(ValidationError):
        Settings()

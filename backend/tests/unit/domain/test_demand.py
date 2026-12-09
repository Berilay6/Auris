"""Unit tests for auris.domain.demand."""

from __future__ import annotations

from datetime import time

import pytest
from pydantic import ValidationError

from auris.domain.demand import DemandProfile, TimeRange


# The default range is the morning peak 07:00-09:00 (R7).
def test_time_range_default() -> None:
    assert TimeRange().to_json_dict() == {"start": "07:00:00", "end": "09:00:00"}


def test_time_range_roundtrip() -> None:
    value = TimeRange(start=time(16, 30), end=time(18, 0))
    assert TimeRange.model_validate(value.to_json_dict()) == value


@pytest.mark.parametrize(
    "data",
    [
        {"start": "09:00", "end": "07:00"},
        {"start": "07:00", "end": "07:00"},
        {"start": "25:00", "end": "26:00"},
        {"start": "07:00+03:00", "end": "09:00+03:00"},
    ],
)
def test_bad_time_range_refused(data: dict) -> None:
    with pytest.raises(ValidationError):
        TimeRange.model_validate(data)


def test_demand_profile_defaults_and_roundtrip() -> None:
    profile = DemandProfile.model_validate({"generatedAt": "2026-12-09T10:00:00Z"})
    data = profile.to_json_dict()
    assert data == {
        "timeProfile": "Peak Hour",
        "timeRange": {"start": "07:00:00", "end": "09:00:00"},
        "generatedAt": "2026-12-09T10:00:00Z",
        "odMatrixRef": "od_matrix.json",
        "tripsFile": "trips.xml",
        "routesFile": "routes.rou.xml",
    }
    assert DemandProfile.model_validate(data) == profile


# File names stay inside the demand folder (R17 path containment).
@pytest.mark.parametrize("name", ["../trips.xml", "sub/trips.xml", "/etc/passwd", ".hidden", ""])
def test_file_name_with_path_refused(name: str) -> None:
    with pytest.raises(ValidationError):
        DemandProfile.model_validate({"generatedAt": "2026-12-09T10:00:00Z", "tripsFile": name})

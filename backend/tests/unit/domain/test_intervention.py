"""Unit tests for auris.domain.intervention."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import ValidationError

from auris.core.config import get_settings
from auris.domain.intervention import (
    PARAMS_MODEL,
    TARGET_KIND,
    BypassParams,
    Intervention,
    InterventionType,
    JunctionConversionParams,
    LaneChangeParams,
    OneWayParams,
    TargetKind,
    get_limits,
    load_limits,
)

REPO_CONFIG = Path(__file__).resolve().parents[4] / "config" / "interventions.yaml"
IID = "8c1d2e3f-4a5b-4c6d-8e7f-9a0b1c2d3e4f"

TEST_LIMITS = """\
lane_count: {min: 1, max: 4}
speed_limit_kmh: {min: 20, max: 60}
junction_types: [TRAFFIC_LIGHT, PRIORITY]
road_types: [highway.primary]
"""

# One valid params example per type, inside TEST_LIMITS.
VALID_PARAMS: dict[InterventionType, dict] = {
    InterventionType.LANE_CLOSURE_OR_ADDITION: {"laneCount": 2},
    InterventionType.ONE_WAY_CONVERSION: {},
    InterventionType.ROAD_TYPE_AND_SPEED_CHANGE: {"speedLimit": 30, "roadType": "highway.primary"},
    InterventionType.JUNCTION_CONVERSION: {"junctionType": "PRIORITY"},
    InterventionType.SLIP_LANE_ADDITION: {"fromEdgeId": "-388696206#2", "toEdgeId": "458180187#0"},
    InterventionType.BYPASS_ADDITION: {"toNodeId": "cluster_1_2", "laneCount": 1, "speedLimit": 40},
}


@pytest.fixture(autouse=True)
def limits_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point AURIS_CONFIG_DIR to a temporary folder with TEST_LIMITS."""
    path = tmp_path / "interventions.yaml"
    path.write_text(TEST_LIMITS, encoding="utf-8")
    monkeypatch.setenv("AURIS_CONFIG_DIR", str(tmp_path))
    get_settings.cache_clear()
    get_limits.cache_clear()
    yield path
    get_settings.cache_clear()
    get_limits.cache_clear()


def make(intervention_type: str, params: object = None, **overrides: object) -> Intervention:
    data: dict[str, object] = {
        "interventionId": IID,
        "interventionType": intervention_type,
        "targetElementId": "-388696206#2",
    }
    if params is not None:
        data["params"] = params
    data.update(overrides)
    return Intervention.model_validate(data)


# --- Types and targets ------------------------------------------------------------------


# The six names of Analysis Report §4.3 / R3, and each one's target kind.
def test_types_and_targets() -> None:
    assert {t.value: TARGET_KIND[t].value for t in InterventionType} == {
        "LANE_CLOSURE_OR_ADDITION": "EDGE",
        "ONE_WAY_CONVERSION": "EDGE",
        "ROAD_TYPE_AND_SPEED_CHANGE": "EDGE",
        "JUNCTION_CONVERSION": "NODE",
        "SLIP_LANE_ADDITION": "NODE",
        "BYPASS_ADDITION": "NODE",
    }
    assert set(PARAMS_MODEL) == set(InterventionType)


def test_unknown_type_refused() -> None:
    with pytest.raises(ValidationError, match="interventionType"):
        make("ROAD_DELETION", {})


def test_lowercase_type_refused() -> None:
    with pytest.raises(ValidationError):
        make("one_way_conversion", {})


# --- Round-trip ---------------------------------------------------------------------------


@pytest.mark.parametrize("intervention_type", list(InterventionType))
def test_roundtrip(intervention_type: InterventionType) -> None:
    item = make(intervention_type, VALID_PARAMS[intervention_type])
    data = item.to_json_dict()
    assert set(data) == {"interventionId", "interventionType", "targetElementId", "params"}
    again = Intervention.model_validate(data)
    assert again == item
    assert isinstance(again.params, PARAMS_MODEL[intervention_type])


def test_params_written_camel_case() -> None:
    item = make("BYPASS_ADDITION", VALID_PARAMS[InterventionType.BYPASS_ADDITION])
    assert item.to_json_dict()["params"] == {"toNodeId": "cluster_1_2", "laneCount": 1, "speedLimit": 40.0}


def test_one_way_params_may_be_omitted() -> None:
    item = make("ONE_WAY_CONVERSION")
    assert isinstance(item.params, OneWayParams)
    assert item.to_json_dict()["params"] == {}
    assert item.target_kind is TargetKind.EDGE


def test_missing_params_refused_when_type_needs_them() -> None:
    with pytest.raises(ValidationError):
        make("LANE_CLOSURE_OR_ADDITION")


# Params of another type are refused (no silent mix-up).
def test_params_of_other_type_refused() -> None:
    with pytest.raises(ValidationError):
        make("JUNCTION_CONVERSION", {"laneCount": 2})


def test_changing_type_after_creation_refused() -> None:
    item = make("LANE_CLOSURE_OR_ADDITION", {"laneCount": 2})
    with pytest.raises(ValidationError):
        item.intervention_type = InterventionType.ONE_WAY_CONVERSION


def test_bad_intervention_id_refused() -> None:
    with pytest.raises(ValidationError):
        make("ONE_WAY_CONVERSION", {}, interventionId="1")


# --- Ranges from interventions.yaml ---------------------------------------------------


# 0 closes the road; otherwise lane_count limits apply (1..4 in TEST_LIMITS).
@pytest.mark.parametrize(("lanes", "ok"), [(0, True), (1, True), (4, True), (5, False), (-1, False)])
def test_lane_count_range(lanes: int, ok: bool) -> None:
    if ok:
        assert make("LANE_CLOSURE_OR_ADDITION", {"laneCount": lanes}).params.lane_count == lanes
    else:
        with pytest.raises(ValidationError, match="laneCount must be between 1 and 4"):
            make("LANE_CLOSURE_OR_ADDITION", {"laneCount": lanes})


# A new bypass road needs at least one lane.
@pytest.mark.parametrize("lanes", [0, 5])
def test_bypass_lane_count_range(lanes: int) -> None:
    with pytest.raises(ValidationError, match="laneCount"):
        BypassParams(to_node_id="n1", lane_count=lanes, speed_limit=40)


@pytest.mark.parametrize(("speed", "ok"), [(20, True), (60, True), (19.9, False), (61, False)])
def test_speed_limit_range(speed: float, ok: bool) -> None:
    params = {"speedLimit": speed}
    if ok:
        assert make("ROAD_TYPE_AND_SPEED_CHANGE", params).params.speed_limit == speed
    else:
        with pytest.raises(ValidationError, match="speedLimit must be between"):
            make("ROAD_TYPE_AND_SPEED_CHANGE", params)


def test_speed_change_needs_speed_or_road_type() -> None:
    with pytest.raises(ValidationError, match="speedLimit, roadType or both"):
        make("ROAD_TYPE_AND_SPEED_CHANGE", {})


def test_unknown_road_type_refused() -> None:
    with pytest.raises(ValidationError, match="roadType"):
        make("ROAD_TYPE_AND_SPEED_CHANGE", {"roadType": "highway.motorway"})


# ROUNDABOUT is a junction type, but TEST_LIMITS does not allow it; DEAD_END is never allowed.
@pytest.mark.parametrize("junction", ["ROUNDABOUT", "DEAD_END"])
def test_junction_type_not_allowed(junction: str) -> None:
    with pytest.raises(ValidationError, match="junctionType must be one of"):
        JunctionConversionParams(junction_type=junction)


def test_slip_lane_needs_two_different_edges() -> None:
    with pytest.raises(ValidationError, match="must differ"):
        make("SLIP_LANE_ADDITION", {"fromEdgeId": "e1", "toEdgeId": "e1"})


# Limits are read from the file each time the cache is cleared.
def test_limits_follow_the_file(limits_file: Path) -> None:
    assert get_limits().lane_count.max == 4
    limits_file.write_text(TEST_LIMITS.replace("max: 4", "max: 8"), encoding="utf-8")
    get_limits.cache_clear()
    assert LaneChangeParams(lane_count=8).lane_count == 8


# --- The limits file itself ---------------------------------------------------------


# The committed config/interventions.yaml loads and matches the agreed values.
def test_repo_limits_file() -> None:
    limits = load_limits(REPO_CONFIG)
    assert (limits.lane_count.min, limits.lane_count.max) == (1, 6)
    assert (limits.speed_limit_kmh.min, limits.speed_limit_kmh.max) == (10, 120)
    assert [t.value for t in limits.junction_types] == ["TRAFFIC_LIGHT", "PRIORITY", "ROUNDABOUT"]
    assert limits.road_types == ["highway.primary", "highway.secondary", "highway.residential"]


@pytest.mark.parametrize(
    "content",
    [
        TEST_LIMITS.replace("{min: 1, max: 4}", "{min: 5, max: 4}"),
        TEST_LIMITS.replace("{min: 1, max: 4}", "{min: 0, max: 4}"),
        TEST_LIMITS.replace("{min: 20, max: 60}", "{min: 0, max: 60}"),
        TEST_LIMITS.replace("PRIORITY]", "DEAD_END]"),
        TEST_LIMITS.replace("road_types: [highway.primary]", "road_types: []"),
        "- just a list\n",
    ],
)
def test_bad_limits_file_refused(tmp_path: Path, content: str) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_limits(path)

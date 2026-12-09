"""Intervention model and its parameter limits.

Analysis Report §4.3 (Intervention), HLD §3.5.3 (closed catalogue, range
checks), R3, R17. An intervention is one item of a scenario's cart: a type
from a closed list of six, the id of the edge or node it targets, and
parameters that depend on the type.

Numeric limits come from <AURIS_CONFIG_DIR>/interventions.yaml. Checks that
need the network (the target exists and has the right kind, the new lane
count differs from the current one, no node is isolated) are done by the
validation gate (HLD MK3), not here.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field, ValidationInfo, field_validator, model_validator

from auris.core.config import get_settings
from auris.domain.base import DomainModel, ElementId, UuidStr
from auris.domain.network import JunctionType

LIMITS_FILE = "interventions.yaml"


class InterventionType(StrEnum):
    """The six intervention types (Analysis Report §4.3, R3)."""

    LANE_CLOSURE_OR_ADDITION = "LANE_CLOSURE_OR_ADDITION"
    ONE_WAY_CONVERSION = "ONE_WAY_CONVERSION"
    ROAD_TYPE_AND_SPEED_CHANGE = "ROAD_TYPE_AND_SPEED_CHANGE"
    JUNCTION_CONVERSION = "JUNCTION_CONVERSION"
    SLIP_LANE_ADDITION = "SLIP_LANE_ADDITION"
    BYPASS_ADDITION = "BYPASS_ADDITION"


class TargetKind(StrEnum):
    """Kind of network element an intervention targets."""

    EDGE = "EDGE"
    NODE = "NODE"


# Analysis Report §4.3 table "interventionType -> Hedef Eleman Tipi".
TARGET_KIND: dict[InterventionType, TargetKind] = {
    InterventionType.LANE_CLOSURE_OR_ADDITION: TargetKind.EDGE,
    InterventionType.ONE_WAY_CONVERSION: TargetKind.EDGE,
    InterventionType.ROAD_TYPE_AND_SPEED_CHANGE: TargetKind.EDGE,
    InterventionType.JUNCTION_CONVERSION: TargetKind.NODE,
    InterventionType.SLIP_LANE_ADDITION: TargetKind.NODE,
    InterventionType.BYPASS_ADDITION: TargetKind.NODE,
}


# --- Limits (config/interventions.yaml) -------------------------------------------------


class IntRange(DomainModel):
    min: int
    max: int

    @model_validator(mode="after")
    def _ordered(self) -> IntRange:
        if self.min > self.max:
            raise ValueError(f"min {self.min} is greater than max {self.max}")
        return self


class FloatRange(DomainModel):
    min: float
    max: float

    @model_validator(mode="after")
    def _ordered(self) -> FloatRange:
        if self.min > self.max:
            raise ValueError(f"min {self.min} is greater than max {self.max}")
        return self


class InterventionLimits(DomainModel):
    """Contents of interventions.yaml (snake_case keys in the file)."""

    lane_count: IntRange
    speed_limit_kmh: FloatRange
    junction_types: list[JunctionType] = Field(min_length=1)
    road_types: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _check(self) -> InterventionLimits:
        if self.lane_count.min < 1:
            raise ValueError("lane_count.min must be at least 1 (0 is only for closing a road)")
        if self.speed_limit_kmh.min <= 0:
            raise ValueError("speed_limit_kmh.min must be greater than 0")
        if JunctionType.DEAD_END in self.junction_types:
            raise ValueError("DEAD_END is not a junction type an intervention may produce")
        return self


def load_limits(path: Path) -> InterventionLimits:
    """Read and check an interventions.yaml file."""
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a mapping, got {type(data).__name__}")
    return InterventionLimits.model_validate(data)


@lru_cache(maxsize=1)
def get_limits() -> InterventionLimits:
    """Limits from <AURIS_CONFIG_DIR>/interventions.yaml, read once.

    Tests that change the file or AURIS_CONFIG_DIR call get_limits.cache_clear().
    """
    return load_limits(get_settings().AURIS_CONFIG_DIR / LIMITS_FILE)


def _check_int(name: str, value: int, limits: IntRange) -> None:
    if not limits.min <= value <= limits.max:
        raise ValueError(f"{name} must be between {limits.min} and {limits.max}, got {value}")


def _check_float(name: str, value: float, limits: FloatRange) -> None:
    if not limits.min <= value <= limits.max:
        raise ValueError(f"{name} must be between {limits.min} and {limits.max}, got {value}")


# --- Parameters of each type ------------------------------------------------------------


class LaneChangeParams(DomainModel):
    """LANE_CLOSURE_OR_ADDITION: new lane count of the target road; 0 closes the road."""

    lane_count: int

    @model_validator(mode="after")
    def _check(self) -> LaneChangeParams:
        if self.lane_count != 0:
            _check_int("laneCount", self.lane_count, get_limits().lane_count)
        return self


class OneWayParams(DomainModel):
    """ONE_WAY_CONVERSION: no parameters. The target edge keeps its direction;
    the edge in the opposite direction is removed."""


class RoadTypeSpeedParams(DomainModel):
    """ROAD_TYPE_AND_SPEED_CHANGE: new speed limit (km/h), new road type, or both."""

    speed_limit: float | None = None
    road_type: str | None = None

    @model_validator(mode="after")
    def _check(self) -> RoadTypeSpeedParams:
        if self.speed_limit is None and self.road_type is None:
            raise ValueError("give speedLimit, roadType or both")
        limits = get_limits()
        if self.speed_limit is not None:
            _check_float("speedLimit", self.speed_limit, limits.speed_limit_kmh)
        if self.road_type is not None and self.road_type not in limits.road_types:
            raise ValueError(f"roadType must be one of {limits.road_types}, got {self.road_type!r}")
        return self


class JunctionConversionParams(DomainModel):
    """JUNCTION_CONVERSION: the junction type the target node gets."""

    junction_type: JunctionType

    @model_validator(mode="after")
    def _check(self) -> JunctionConversionParams:
        allowed = get_limits().junction_types
        if self.junction_type not in allowed:
            names = [t.value for t in allowed]
            raise ValueError(f"junctionType must be one of {names}, got {self.junction_type.value}")
        return self


class SlipLaneParams(DomainModel):
    """SLIP_LANE_ADDITION: the turn at the target node that gets its own lane."""

    from_edge_id: ElementId
    to_edge_id: ElementId

    @model_validator(mode="after")
    def _check(self) -> SlipLaneParams:
        if self.from_edge_id == self.to_edge_id:
            raise ValueError("fromEdgeId and toEdgeId must differ")
        return self


class BypassParams(DomainModel):
    """BYPASS_ADDITION: a new road from the target node to another node."""

    to_node_id: ElementId
    lane_count: int
    speed_limit: float

    @model_validator(mode="after")
    def _check(self) -> BypassParams:
        limits = get_limits()
        _check_int("laneCount", self.lane_count, limits.lane_count)
        _check_float("speedLimit", self.speed_limit, limits.speed_limit_kmh)
        return self


InterventionParams = (
    LaneChangeParams
    | OneWayParams
    | RoadTypeSpeedParams
    | JunctionConversionParams
    | SlipLaneParams
    | BypassParams
)

PARAMS_MODEL: dict[InterventionType, type[DomainModel]] = {
    InterventionType.LANE_CLOSURE_OR_ADDITION: LaneChangeParams,
    InterventionType.ONE_WAY_CONVERSION: OneWayParams,
    InterventionType.ROAD_TYPE_AND_SPEED_CHANGE: RoadTypeSpeedParams,
    InterventionType.JUNCTION_CONVERSION: JunctionConversionParams,
    InterventionType.SLIP_LANE_ADDITION: SlipLaneParams,
    InterventionType.BYPASS_ADDITION: BypassParams,
}


class Intervention(DomainModel):
    """One intervention of a scenario (Analysis Report §4.3).

    ``params`` is checked with the parameter model of ``intervention_type``
    (see PARAMS_MODEL). An unknown type is refused.
    """

    intervention_id: UuidStr
    intervention_type: InterventionType
    target_element_id: ElementId
    params: InterventionParams = Field(default_factory=dict, validate_default=True)

    @field_validator("params", mode="before")
    @classmethod
    def _parse_params(cls, value: Any, info: ValidationInfo) -> DomainModel:
        intervention_type = info.data.get("intervention_type")
        if intervention_type is None:
            raise ValueError("params cannot be checked without a valid interventionType")
        model = PARAMS_MODEL[intervention_type]
        if isinstance(value, model):
            return value
        if isinstance(value, DomainModel):
            value = value.model_dump()
        return model.model_validate(value)

    @model_validator(mode="after")
    def _params_match_type(self) -> Intervention:
        # Guards against changing intervention_type after creation.
        if not isinstance(self.params, PARAMS_MODEL[self.intervention_type]):
            raise ValueError("params do not match interventionType")
        return self

    @property
    def target_kind(self) -> TargetKind:
        """EDGE or NODE: which kind of element target_element_id must name."""
        return TARGET_KIND[self.intervention_type]

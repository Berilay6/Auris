"""Unit tests for auris.api.schemas.intervention (SCRUM-29)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from auris.api.schemas.intervention import InterventionCreateRequest
from auris.domain import Intervention, InterventionType

IID = "1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"
EDGE = "-388696206#2"
NODE = "42432847"

# One valid request per intervention type.
VALID = {
    "LANE_CLOSURE_OR_ADDITION": (EDGE, {"laneCount": 0}),
    "ONE_WAY_CONVERSION": (EDGE, {}),
    "ROAD_TYPE_AND_SPEED_CHANGE": (EDGE, {"speedLimit": 30.0, "roadType": None}),
    "JUNCTION_CONVERSION": (NODE, {"junctionType": "ROUNDABOUT"}),
    "SLIP_LANE_ADDITION": (NODE, {"fromEdgeId": "588157336#0", "toEdgeId": "505778913#0"}),
    "BYPASS_ADDITION": (NODE, {"toNodeId": "42432856", "laneCount": 1, "speedLimit": 40.0}),
}


def request(intervention_type: str, **overrides: object) -> dict:
    target, params = VALID[intervention_type]
    data = {
        "interventionType": intervention_type,
        "targetElementId": target,
        "params": params,
    }
    data.update(overrides)
    return data


def test_every_type_is_covered() -> None:
    assert set(VALID) == {item.value for item in InterventionType}


@pytest.mark.parametrize("intervention_type", sorted(VALID))
def test_request_becomes_a_domain_intervention(intervention_type: str) -> None:
    body = InterventionCreateRequest.model_validate(request(intervention_type))
    item = body.to_intervention(IID)
    expected = {"interventionId": IID, **request(intervention_type)}
    assert item == Intervention.model_validate(expected)
    assert item.to_json_dict() == expected


def test_params_may_be_left_out_when_the_type_has_none() -> None:
    data = request("ONE_WAY_CONVERSION")
    del data["params"]
    assert InterventionCreateRequest.model_validate(data).to_json_dict()["params"] == {}


@pytest.mark.parametrize(
    ("intervention_type", "overrides"),
    [
        ("LANE_CLOSURE_OR_ADDITION", {"params": {"laneCount": 99}}),
        ("LANE_CLOSURE_OR_ADDITION", {"params": {}}),
        ("LANE_CLOSURE_OR_ADDITION", {"params": {"speedLimit": 30}}),  # params of another type
        ("LANE_CLOSURE_OR_ADDITION", {"params": None}),
        ("ROAD_TYPE_AND_SPEED_CHANGE", {"params": {"speedLimit": 500}}),
        ("JUNCTION_CONVERSION", {"params": {"junctionType": "DEAD_END"}}),
        ("ONE_WAY_CONVERSION", {"targetElementId": ""}),
        ("ONE_WAY_CONVERSION", {"interventionType": "DEMOLITION"}),
        ("ONE_WAY_CONVERSION", {"interventionId": IID}),  # ids are made by the server
    ],
)
def test_bad_request_refused(intervention_type: str, overrides: dict) -> None:
    with pytest.raises(ValidationError):
        InterventionCreateRequest.model_validate(request(intervention_type, **overrides))

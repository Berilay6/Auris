"""Unit tests for auris.domain.network."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from auris.domain.network import (
    BaseNetwork,
    Edge,
    JunctionType,
    Node,
    kmh_to_ms,
    ms_to_kmh,
)

SHA = "3b49d1128de67eab08bb9ca61330df1a1bf7702e7a25d7310035cc3d60a21818"


def node(node_id: str, junction_type: str = "TRAFFIC_LIGHT") -> dict[str, object]:
    return {
        "nodeId": node_id,
        "latitude": 40.758,
        "longitude": -73.970,
        "junctionType": junction_type,
    }


def edge(edge_id: str = "-388696206#2", from_node: str = "a", to_node: str = "b") -> dict:
    return {
        "edgeId": edge_id,
        "fromNode": from_node,
        "toNode": to_node,
        "laneCount": 3,
        "speedLimit": 40.0,
        "length": 81.5,
    }


def network(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "sha256": SHA,
        "nodes": [node("a"), node("b", "DEAD_END")],
        "edges": [edge()],
    }
    data.update(overrides)
    return data


# Every model written to JSON and read back is equal to the original.
@pytest.mark.parametrize(
    ("model", "data"),
    [(Node, node("cluster_1_2")), (Edge, edge()), (BaseNetwork, network())],
)
def test_roundtrip(model: type, data: dict) -> None:
    obj = model.model_validate(data)
    assert model.model_validate(obj.to_json_dict()) == obj


# Field names follow the Analysis Report (§4.3).
def test_json_names() -> None:
    assert set(Node.model_validate(node("a")).to_json_dict()) == {
        "nodeId", "latitude", "longitude", "junctionType",
    }
    assert set(Edge.model_validate(edge()).to_json_dict()) == {
        "edgeId", "fromNode", "toNode", "laneCount", "speedLimit", "length",
    }
    assert set(BaseNetwork.model_validate(network()).to_json_dict()) == {
        "fileName", "sha256", "nodes", "edges",
    }


def test_base_network_defaults() -> None:
    base = BaseNetwork(sha256=SHA)
    assert base.file_name == "base.net.xml"
    assert base.nodes == [] and base.edges == []


def test_junction_types() -> None:
    assert [t.value for t in JunctionType] == [
        "TRAFFIC_LIGHT", "PRIORITY", "ROUNDABOUT", "DEAD_END",
    ]


def test_unknown_junction_type_refused() -> None:
    with pytest.raises(ValidationError):
        Node.model_validate(node("a", "traffic_light"))


@pytest.mark.parametrize(
    "overrides",
    [
        {"laneCount": 0},
        {"speedLimit": 0},
        {"speedLimit": -10},
        {"length": 0},
        {"edgeId": ""},
        {"toNode": "a"},  # same node at both ends
    ],
)
def test_bad_edge_refused(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        Edge.model_validate({**edge(), **overrides})


@pytest.mark.parametrize("overrides", [{"latitude": 91}, {"longitude": -181}])
def test_bad_coordinates_refused(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        Node.model_validate({**node("a"), **overrides})


# Each edge connects exactly two nodes of the network (Analysis Report §4.3).
def test_edge_with_unknown_node_refused() -> None:
    with pytest.raises(ValidationError, match="unknown node"):
        BaseNetwork.model_validate(network(edges=[edge(to_node="missing")]))


@pytest.mark.parametrize(
    "overrides",
    [
        {"nodes": [node("a"), node("a")]},
        {"edges": [edge(), edge()]},
    ],
)
def test_duplicate_ids_refused(overrides: dict) -> None:
    with pytest.raises(ValidationError, match="not unique"):
        BaseNetwork.model_validate(network(**overrides))


def test_bad_sha256_refused() -> None:
    with pytest.raises(ValidationError):
        BaseNetwork(sha256="abc")


# The pilot network speed: 11.18 m/s in SUMO is about 40 km/h.
def test_speed_conversion() -> None:
    assert ms_to_kmh(11.18) == pytest.approx(40.248)
    assert kmh_to_ms(ms_to_kmh(11.18)) == pytest.approx(11.18)

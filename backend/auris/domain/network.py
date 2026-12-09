"""Road network models: BaseNetwork, Node, Edge.

HLD Figure 4 "Temel Ağ" (base_network/base.net.xml, read-only) and Analysis
Report §4.3 (Network, Node, Edge). The base network is never changed (HLD MK2):
scenarios work on their own copy (scenarios/<id>/modified.net.xml).

Units: speed_limit in km/h (Analysis Report §4.3), length in metres. SUMO
uses m/s; code that writes SUMO files converts with ``kmh_to_ms``.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field, model_validator

from auris.domain.base import DomainModel, ElementId, Sha256Hex

BASE_NETWORK_FILE = "base.net.xml"


class JunctionType(StrEnum):
    """Junction type of a node (Analysis Report §4.3, plus DEAD_END).

    DEAD_END is not in the Analysis Report. In the pilot network it marks the
    open ends where the pilot boundary cuts an avenue (3 nodes), and closing a
    road on a working copy can create more. Interventions never convert a
    junction into a DEAD_END.
    """

    TRAFFIC_LIGHT = "TRAFFIC_LIGHT"
    PRIORITY = "PRIORITY"
    ROUNDABOUT = "ROUNDABOUT"
    DEAD_END = "DEAD_END"


class Node(DomainModel):
    """A junction, a dead end or a point where roads meet."""

    node_id: ElementId
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    junction_type: JunctionType


class Edge(DomainModel):
    """A directed road segment between two nodes (one direction of one block).

    Internal SUMO edges (ids starting with ":") are not segments and are not
    modelled.
    """

    edge_id: ElementId
    from_node: ElementId
    to_node: ElementId
    lane_count: int = Field(ge=1)
    speed_limit: float = Field(gt=0, description="km/h")
    length: float = Field(gt=0, description="metres")

    @model_validator(mode="after")
    def _ends_differ(self) -> Edge:
        if self.from_node == self.to_node:
            raise ValueError(f"edge {self.edge_id!r} starts and ends at the same node")
        return self


class BaseNetwork(DomainModel):
    """The read-only base network of the pilot region.

    ``sha256`` is the digest of base.net.xml (``auris.network.bootstrap.sha256_of``).
    Jobs copy it, so a result can be traced back to the exact network (HLD TH3, TH6).
    ``nodes`` and ``edges`` are empty when only the identity of the network is needed.
    """

    file_name: str = BASE_NETWORK_FILE
    sha256: Sha256Hex
    nodes: list[Node] = Field(default_factory=list)
    edges: list[Edge] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_topology(self) -> BaseNetwork:
        node_ids = [node.node_id for node in self.nodes]
        if len(set(node_ids)) != len(node_ids):
            raise ValueError("node ids are not unique")
        edge_ids = [edge.edge_id for edge in self.edges]
        if len(set(edge_ids)) != len(edge_ids):
            raise ValueError("edge ids are not unique")
        if self.edges:
            known = set(node_ids)
            for edge in self.edges:
                for end in (edge.from_node, edge.to_node):
                    if end not in known:
                        raise ValueError(f"edge {edge.edge_id!r} uses unknown node {end!r}")
        return self


def kmh_to_ms(speed_kmh: float) -> float:
    """Convert km/h (domain unit) to m/s (SUMO unit)."""
    return speed_kmh / 3.6


def ms_to_kmh(speed_ms: float) -> float:
    """Convert m/s (SUMO unit) to km/h (domain unit)."""
    return speed_ms * 3.6

"""API response schemas for `GET /api/network` and `GET /api/system/status` (SCRUM-29, SCRUM-31)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from auris.domain.base import DomainModel


class GeoJsonFeatureCollection(DomainModel):
    """RFC 7946 GeoJSON FeatureCollection wrapper."""

    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[dict[str, Any]] = Field(default_factory=list)


class NetworkLayersResponse(DomainModel):
    """Two-layer road network payload returned by `GET /api/network` (`edges` + `nodes`)."""

    edges: GeoJsonFeatureCollection
    nodes: GeoJsonFeatureCollection


class SystemStatusResponse(DomainModel):
    """Cold-start and runtime readiness payload returned by `GET /api/system/status` (SCRUM-29)."""

    base_network: Literal["ok", "missing", "corrupt"]
    demand: dict[str, Literal["ok", "missing"]]
    queue: Literal["ok", "down"]
    breaker_open: bool = False
    disk_low: bool = False

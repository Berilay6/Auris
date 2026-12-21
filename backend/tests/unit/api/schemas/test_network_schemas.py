"""Unit tests for `/api/network` and `/api/system/status` schemas in auris.api.schemas.network (SCRUM-31)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from auris.api.schemas.network import (
    GeoJsonFeatureCollection,
    NetworkLayersResponse,
    SystemStatusResponse,
)


def test_network_layers_response_defaults_and_validation() -> None:
    layers = NetworkLayersResponse(
        edges=GeoJsonFeatureCollection(features=[{"type": "Feature", "id": "e1"}]),
        nodes=GeoJsonFeatureCollection(),
    )
    data = layers.to_json_dict()
    assert data["edges"]["type"] == "FeatureCollection"
    assert len(data["edges"]["features"]) == 1
    assert data["nodes"]["features"] == []
    assert NetworkLayersResponse.model_validate(data) == layers


def test_system_status_response_camel_case_and_enum_validation() -> None:
    status = SystemStatusResponse(
        base_network="corrupt",
        demand={"07:00-09:00": "missing"},
        queue="down",
        breaker_open=True,
        disk_low=False,
    )
    assert status.to_json_dict() == {
        "baseNetwork": "corrupt",
        "demand": {"07:00-09:00": "missing"},
        "queue": "down",
        "breakerOpen": True,
        "diskLow": False,
    }

    with pytest.raises(ValidationError):
        SystemStatusResponse(
            base_network="invalid",  # type: ignore[arg-type]
            demand={},
            queue="ok",
        )

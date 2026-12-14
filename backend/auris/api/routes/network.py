"""Road network GeoJSON endpoint (`GET /api/network`) with integrity check and in-memory cache (SCRUM-31)."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

from auris.api.deps import DataLayoutDep
from auris.api.schemas.errors import (
    ERR_BASE_NETWORK_CORRUPT,
    ERR_BASE_NETWORK_MISSING,
    ApiErrorResponse,
)
from auris.api.schemas.network import NetworkLayersResponse
from auris.network.geojson_exporter import net_to_network_layers
from auris.orchestration.system_status import inspect_base_network

router = APIRouter(prefix="/api", tags=["network"])

_CACHE_LOCK = threading.Lock()
# Keyed by (resolved_net_path, verified_sha256) -> pre-serialized UTF-8 JSON bytes
_NETWORK_JSON_CACHE: dict[tuple[str, str], bytes] = {}


def clear_network_cache() -> None:
    """Clear the in-memory GeoJSON cache (used by tests)."""
    with _CACHE_LOCK:
        _NETWORK_JSON_CACHE.clear()


def get_cached_network_json(net_path: Path, sha256: str) -> bytes:
    """Return compact UTF-8 JSON bytes for `{edges, nodes}`, parsing via `sumolib` once per `(path, sha256)`."""
    key = (str(net_path.resolve()), sha256)
    with _CACHE_LOCK:
        cached = _NETWORK_JSON_CACHE.get(key)
    if cached is not None:
        return cached

    layers = net_to_network_layers(net_path)
    payload = json.dumps(layers, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")

    with _CACHE_LOCK:
        _NETWORK_JSON_CACHE[key] = payload
    return payload


@router.get(
    "/network",
    response_model=NetworkLayersResponse,
    responses={
        503: {
            "model": ApiErrorResponse,
            "description": "Base network is missing or fails SHA-256 verification against manifest.json.",
        }
    },
)
def get_network(layout: DataLayoutDep) -> Response:
    check = inspect_base_network(layout)

    if check.status == "missing":
        err = ApiErrorResponse(
            code=ERR_BASE_NETWORK_MISSING,
            message="Base network files are missing; map cannot be loaded.",
            suggestion="Run `python -m auris.cli.bootstrap_network` to initialize auris-data/base_network/.",
        )
        return JSONResponse(status_code=503, content=err.to_json_dict())

    if check.status == "corrupt" or check.sha256 is None:
        err = ApiErrorResponse(
            code=ERR_BASE_NETWORK_CORRUPT,
            message="Base network integrity check failed against manifest.json.",
            suggestion="Regenerate the base network with `python -m auris.cli.build_base_network --force`.",
        )
        return JSONResponse(status_code=503, content=err.to_json_dict())

    try:
        payload = get_cached_network_json(check.net_path, check.sha256)
    except Exception:
        err = ApiErrorResponse(
            code=ERR_BASE_NETWORK_CORRUPT,
            message="Base network XML could not be parsed into GeoJSON.",
            suggestion="Regenerate the base network with `python -m auris.cli.build_base_network --force`.",
        )
        return JSONResponse(status_code=503, content=err.to_json_dict())

    return Response(content=payload, media_type="application/json")

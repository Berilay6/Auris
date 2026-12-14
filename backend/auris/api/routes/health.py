"""Liveness (`/api/health`) and cold-start readiness (`/api/system/status`) routes (SCRUM-20, SCRUM-31)."""

from __future__ import annotations

from fastapi import APIRouter

from auris.api.deps import DataLayoutDep
from auris.api.schemas.network import SystemStatusResponse
from auris.orchestration.system_status import check_system_status

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/system/status", response_model=SystemStatusResponse)
def system_status(layout: DataLayoutDep) -> dict[str, object]:
    status = check_system_status(layout)
    return SystemStatusResponse(
        base_network=status.base_network,
        demand=status.demand,
        queue=status.queue,
        breaker_open=status.breaker_open,
        disk_low=status.disk_low,
    ).to_json_dict()

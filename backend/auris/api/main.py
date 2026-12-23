"""FastAPI application factory with HLD §3.7.1 cold-start readiness check (SCRUM-31)."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from auris import __version__
from auris.api.deps import get_data_layout
from auris.api.error_handlers import install_error_handlers
from auris.api.routes import health, jobs, network, results, scenarios, simulate
from auris.core.logging import setup_logging
from auris.orchestration.system_status import check_system_status, inspect_base_network

log = logging.getLogger("auris.api")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Verify data artifacts on startup and pre-warm the immutable base-network GeoJSON cache."""
    layout = get_data_layout()
    base_check = inspect_base_network(layout)
    status = check_system_status(layout)

    if base_check.status == "ok" and base_check.sha256 is not None:
        try:
            payload = network.get_cached_network_json(base_check.net_path, base_check.sha256)
            log.info(
                "Cold-start base network ready (sha256=%s, cached_bytes=%d, demand=%s)",
                base_check.sha256[:12],
                len(payload),
                status.demand,
            )
        except Exception:
            log.warning("Cold-start GeoJSON cache warm-up failed; /api/network will report corrupt")
    else:
        log.warning(
            "Cold-start check degraded: baseNetwork=%s (%s), demand=%s",
            base_check.status,
            base_check.detail or "not ready",
            status.demand,
        )

    yield


def create_app() -> FastAPI:
    setup_logging()
    app = FastAPI(
        title="Auris API",
        version=__version__,
        description="Akıllı Trafik Akış Simülasyonu ve Yol Tasarım Karar Destek Sistemi",
        lifespan=lifespan,
    )
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(network.router)
    app.include_router(scenarios.router)
    app.include_router(simulate.router)
    app.include_router(jobs.router)
    app.include_router(results.router)
    return app


app = create_app()

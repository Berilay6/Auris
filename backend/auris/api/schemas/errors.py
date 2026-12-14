"""Standardized API error payload schemas (SCRUM-29, SCRUM-31; HLD §3.7.3)."""

from __future__ import annotations

from auris.domain.base import DomainModel

ERR_BASE_NETWORK_MISSING = "BASE_NETWORK_MISSING"
ERR_BASE_NETWORK_CORRUPT = "BASE_NETWORK_CORRUPT"


class ApiErrorResponse(DomainModel):
    """Flat error payload returned on 4xx/5xx domain and readiness failures."""

    code: str
    message: str
    suggestion: str | None = None

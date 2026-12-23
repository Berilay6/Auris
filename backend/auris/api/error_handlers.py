"""Turns exceptions into the flat error bodies of the API contract (SCRUM-29; HLD §3.6.3, R15).

Routes raise ``ApiError(code)``; status and texts come from ``ERROR_CATALOG``.
Request validation errors become HTTP 400 ``INVALID_REQUEST`` instead of
FastAPI's default HTTP 422 with ``{"detail": [...]}``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from auris.api.schemas.errors import (
    ERR_INVALID_REQUEST,
    ERROR_CATALOG,
    ApiErrorResponse,
    build_error_body,
)
from auris.storage.layout import InvalidIdError

# The message quotes parts of the request, so its length is limited.
MAX_PROBLEMS = 3
MAX_MESSAGE_LENGTH = 500

_VALUE_ERROR_PREFIX = "Value error, "


class ApiError(Exception):
    """An error of the catalogue. Raise it in a route to send its HTTP status and body."""

    def __init__(
        self,
        code: str,
        *,
        message: str | None = None,
        isolated_nodes: list[str] | None = None,
    ) -> None:
        self.status: int = ERROR_CATALOG[code].status
        self.body: ApiErrorResponse = build_error_body(
            code, message=message, isolated_nodes=isolated_nodes
        )
        super().__init__(f"{code}: {self.body.message}")


def describe_validation_errors(errors: Sequence[dict[str, Any]]) -> str:
    """One readable line, for example ``params: laneCount must be between 1 and 6, got 99``."""
    problems = []
    for error in errors[:MAX_PROBLEMS]:
        # loc starts with the part of the request: ("body", "params", "laneCount").
        # For broken JSON it ends with a character position, which is of no use here.
        source, *path = error["loc"]
        if error["type"] == "json_invalid":
            path = []
        where = ".".join(str(part) for part in path) or str(source)
        problems.append(f"{where}: {error['msg'].removeprefix(_VALUE_ERROR_PREFIX)}")
    if len(errors) > MAX_PROBLEMS:
        problems.append(f"and {len(errors) - MAX_PROBLEMS} more")
    text = "; ".join(problems)
    if len(text) > MAX_MESSAGE_LENGTH:
        text = text[: MAX_MESSAGE_LENGTH - 3] + "..."
    return text


def _respond(error: ApiError) -> JSONResponse:
    return JSONResponse(status_code=error.status, content=error.body.to_json_dict())


async def _handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
    return _respond(exc)


async def _handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    return _respond(ApiError(ERR_INVALID_REQUEST, message=describe_validation_errors(exc.errors())))


async def _handle_invalid_id(_request: Request, exc: InvalidIdError) -> JSONResponse:
    message = str(exc)[:MAX_MESSAGE_LENGTH]
    return _respond(ApiError(ERR_INVALID_REQUEST, message=message))


def _hide_default_422(app: FastAPI) -> None:
    """Remove the HTTP 422 answers FastAPI documents by itself: this API never sends them."""
    build_schema = app.openapi

    def openapi() -> dict[str, Any]:
        schema = build_schema()
        for path in schema.get("paths", {}).values():
            for operation in path.values():
                operation["responses"].pop("422", None)
        models = schema.get("components", {}).get("schemas", {})
        for name in ("HTTPValidationError", "ValidationError"):
            models.pop(name, None)
        return schema

    app.openapi = openapi  # type: ignore[method-assign]


def install_error_handlers(app: FastAPI) -> None:
    """Register the handlers above. ``create_app()`` calls this once."""
    app.add_exception_handler(ApiError, _handle_api_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _handle_validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(InvalidIdError, _handle_invalid_id)  # type: ignore[arg-type]
    _hide_default_422(app)

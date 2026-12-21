"""Unit tests for standardized API error schemas in auris.api.schemas.errors (SCRUM-31)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from auris.api.schemas.errors import (
    ERR_BASE_NETWORK_CORRUPT,
    ERR_BASE_NETWORK_MISSING,
    ApiErrorResponse,
)


def test_api_error_response_round_trip_and_strict_fields() -> None:
    err = ApiErrorResponse(
        code=ERR_BASE_NETWORK_MISSING,
        message="Base network is missing.",
        suggestion="Run bootstrap.",
    )
    payload = err.to_json_dict()
    assert payload == {
        "code": "BASE_NETWORK_MISSING",
        "message": "Base network is missing.",
        "suggestion": "Run bootstrap.",
    }
    assert ApiErrorResponse.model_validate(payload) == err

    minimal = ApiErrorResponse(code=ERR_BASE_NETWORK_CORRUPT, message="Checksum mismatch.")
    assert minimal.to_json_dict()["suggestion"] is None

    with pytest.raises(ValidationError):
        ApiErrorResponse.model_validate({"code": "X", "message": "Y", "unexpected": 1})

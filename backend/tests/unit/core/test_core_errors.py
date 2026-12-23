"""Unit tests for auris.core.errors (SCRUM-26)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from auris.core.errors import NotFoundError
from auris.domain import Scenario
from auris.storage.layout import InvalidIdError

SID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"


# The error keeps what was asked for, so the API can build its 404 message.
def test_not_found_keeps_kind_and_id() -> None:
    error = NotFoundError("scenario", SID)
    assert error.kind == "scenario"
    assert error.item_id == SID
    assert str(error) == f"scenario not found: {SID}"


# "Not found" (404) can never be caught as a bad request (400), and the other way round.
def test_not_found_is_not_a_value_error() -> None:
    assert issubclass(NotFoundError, LookupError)
    assert not issubclass(NotFoundError, ValueError)
    assert not issubclass(InvalidIdError, LookupError)
    assert not issubclass(ValidationError, LookupError)
    with pytest.raises(ValueError) as info:
        Scenario.model_validate({})
    assert not isinstance(info.value, LookupError)

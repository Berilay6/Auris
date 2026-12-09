"""Unit tests for auris.domain.base."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from auris.domain.base import (
    DomainModel,
    ElementId,
    Sha256Hex,
    UtcDatetime,
    UuidStr,
    utc_now,
)

VALID_ID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"
VALID_SHA = "3b49d1128de67eab08bb9ca61330df1a1bf7702e7a25d7310035cc3d60a21818"


class Sample(DomainModel):
    sample_id: UuidStr
    digest: Sha256Hex
    created_at: UtcDatetime
    element_id: ElementId
    value: float = 0.0


def make(**overrides: object) -> Sample:
    data: dict[str, object] = {
        "sampleId": VALID_ID,
        "digest": VALID_SHA,
        "createdAt": "2026-12-09T07:00:00Z",
        "elementId": "-388696206#2",
    }
    data.update(overrides)
    return Sample.model_validate(data)


# JSON keys are camelCase; Python attributes stay snake_case.
def test_json_keys_are_camel_case() -> None:
    data = make().to_json_dict()
    assert set(data) == {"sampleId", "digest", "createdAt", "elementId", "value"}


# snake_case names are accepted too, so Python code can build models directly.
def test_snake_case_names_accepted() -> None:
    sample = Sample(
        sample_id=VALID_ID,
        digest=VALID_SHA,
        created_at=datetime(2026, 12, 9, 7, tzinfo=UTC),
        element_id="cluster_1_2",
    )
    assert sample.sample_id == VALID_ID


# A model written to JSON and read back is equal to the original.
def test_roundtrip() -> None:
    sample = make(value=1.5)
    assert Sample.model_validate(sample.to_json_dict()) == sample


# UTC times are written with a "Z" suffix.
def test_datetime_written_as_utc_z() -> None:
    assert make().to_json_dict()["createdAt"] == "2026-12-09T07:00:00Z"


# Times in another zone are stored in UTC.
def test_datetime_converted_to_utc() -> None:
    istanbul = timezone(timedelta(hours=3))
    sample = make(createdAt=datetime(2026, 12, 9, 10, tzinfo=istanbul))
    assert sample.created_at == datetime(2026, 12, 9, 7, tzinfo=UTC)
    assert sample.created_at.utcoffset() == timedelta(0)


# A time without a time zone is refused: it would be read differently on each machine.
def test_naive_datetime_refused() -> None:
    with pytest.raises(ValidationError):
        make(createdAt="2026-12-09T07:00:00")


# Ids follow the data folder rule: lowercase UUID in standard form only.
@pytest.mark.parametrize(
    "bad_id",
    [
        VALID_ID.upper(),
        "{" + VALID_ID + "}",
        VALID_ID.replace("-", ""),
        "../etc",
        "",
        "not-a-uuid",
    ],
)
def test_bad_uuid_refused(bad_id: str) -> None:
    with pytest.raises(ValidationError):
        make(sampleId=bad_id)


@pytest.mark.parametrize("bad_sha", [VALID_SHA.upper(), VALID_SHA[:-1], "sha256:" + VALID_SHA])
def test_bad_sha256_refused(bad_sha: str) -> None:
    with pytest.raises(ValidationError):
        make(digest=bad_sha)


def test_empty_element_id_refused() -> None:
    with pytest.raises(ValidationError):
        make(elementId="")


# NaN and Infinity are refused, because atomic_write_json cannot write them.
@pytest.mark.parametrize("bad_value", [math.nan, math.inf, -math.inf])
def test_nan_and_infinity_refused(bad_value: float) -> None:
    with pytest.raises(ValidationError):
        make(value=bad_value)


# Unknown keys are refused, so a typo in a file is not silently dropped.
def test_unknown_key_refused() -> None:
    with pytest.raises(ValidationError):
        make(unknownKey=1)


# Assignments are checked like constructor arguments.
def test_assignment_validated() -> None:
    sample = make()
    with pytest.raises(ValidationError):
        sample.sample_id = "bad"


def test_utc_now_is_utc() -> None:
    assert utc_now().utcoffset() == timedelta(0)

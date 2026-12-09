"""Shared base class and field types of the domain models.

The domain models are in-memory entities (HLD MK5: no database, no ORM).
They describe the files under the data root, but never read or write them:
the stores in ``auris.storage`` do that.

JSON keys are camelCase (``jobId``, ``createdAt``) in files and in the API.
Python attributes stay snake_case. Turn a model into JSON-ready data with
``to_json_dict()`` and read it back with ``Model.model_validate(data)``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, StringConstraints
from pydantic.alias_generators import to_camel

from auris.storage.layout import _check_id


class DomainModel(BaseModel):
    """Base class of every domain model.

    - camelCase aliases; Python code may still use the snake_case names.
    - Unknown keys are refused, so a typo in a file is not silently dropped.
    - NaN and Infinity are refused: ``atomic_write_json`` cannot write them.
    - Assignments are validated like constructor arguments.
    """

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        allow_inf_nan=False,
        validate_assignment=True,
    )

    def to_json_dict(self) -> dict[str, Any]:
        """Return JSON-ready data with camelCase keys, for files and API responses."""
        return self.model_dump(mode="json", by_alias=True)


def _uuid_str(value: str) -> str:
    # Same rule as the data folders: lowercase UUID in standard form only.
    _check_id(value)
    return value


def _to_utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


# A lowercase UUID string such as 3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d.
# Ids of scenarios, jobs and interventions; make new ones with str(uuid.uuid4()).
UuidStr = Annotated[str, AfterValidator(_uuid_str)]

# SHA-256 digest as 64 lowercase hex characters, as auris.network.bootstrap.sha256_of() returns it.
Sha256Hex = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]

# A point in time with a time zone, stored in UTC and written as "2026-12-09T07:00:00Z".
# A datetime without a time zone is refused.
UtcDatetime = Annotated[AwareDatetime, AfterValidator(_to_utc)]

# Id of an element of the SUMO network, for example "-388696206#2" or "cluster_123_456".
# Kept as text: never convert it to a number.
ElementId = Annotated[str, StringConstraints(min_length=1)]


def utc_now() -> datetime:
    """Current time in UTC, for createdAt and similar fields."""
    return datetime.now(UTC)

"""Schemas for the scenario endpoints `/api/scenarios` (SCRUM-29; R3).

A single scenario is always answered with the domain model ``Scenario``.
"""

from __future__ import annotations

from pydantic import Field

from auris.domain.base import DomainModel, UuidStr
from auris.domain.scenario import Scenario


class ScenarioCreateRequest(DomainModel):
    """Body of `POST /api/scenarios`.

    The server sets the id, the creation time and the type: a scenario made
    through the API is always an INTERVENTION scenario with an empty list.
    The limits are the same as in ``Scenario``.
    """

    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)


class ScenarioListResponse(DomainModel):
    """Body of `GET /api/scenarios`: the user's scenarios and which one is active.

    The BASELINE scenario is not in the list: the user cannot edit or activate it.
    """

    active_scenario_id: UuidStr | None = None
    scenarios: list[Scenario] = Field(default_factory=list)

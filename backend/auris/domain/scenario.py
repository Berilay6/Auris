"""Scenario model.

HLD Figure 4 "Senaryo" (scenarios/<id>/scenario.json) with the intervention
list embedded in the same file, and Analysis Report §4.3 (BaseScenario and
ModifiedScenario, here one class with a ``scenario_type`` field).

- BASELINE: the unchanged base network; it never has interventions. It is
  run once at setup and its result is kept (HLD §3.7.1).
- INTERVENTION: the user's working scenario. Its list is the cart of screen
  S2. It may be empty: the scenario exists before the first intervention is
  added and after the last one is removed. A run of an empty scenario is a
  run of the baseline (HLD §3.7.3); the API decides how to answer it.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field, model_validator

from auris.domain.base import DomainModel, UtcDatetime, UuidStr
from auris.domain.intervention import Intervention


class ScenarioType(StrEnum):
    BASELINE = "BASELINE"
    INTERVENTION = "INTERVENTION"


class Scenario(DomainModel):
    """A scenario and its interventions (one scenario.json file)."""

    scenario_id: UuidStr
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    scenario_type: ScenarioType
    created_at: UtcDatetime
    interventions: list[Intervention] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check(self) -> Scenario:
        if self.scenario_type is ScenarioType.BASELINE and self.interventions:
            raise ValueError("a BASELINE scenario has no interventions")
        ids = [item.intervention_id for item in self.interventions]
        if len(set(ids)) != len(ids):
            raise ValueError("intervention ids are not unique in the scenario")
        return self

    def find_intervention(self, intervention_id: str) -> Intervention | None:
        """Return the intervention with this id, or None."""
        for item in self.interventions:
            if item.intervention_id == intervention_id:
                return item
        return None

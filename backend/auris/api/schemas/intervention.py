"""Request schema for `POST /api/scenarios/{id}/interventions` (SCRUM-29; R3, R17)."""

from __future__ import annotations

from typing import Any

from pydantic import Field, ValidationInfo, field_validator

from auris.domain.base import DomainModel, ElementId
from auris.domain.intervention import (
    PARAMS_MODEL,
    Intervention,
    InterventionParams,
    InterventionType,
)


class InterventionCreateRequest(DomainModel):
    """A new intervention, without an id: the server creates the id.

    ``params`` is checked with the domain model of ``interventionType``, so the
    limits of config/interventions.yaml apply here too. Whether the target
    exists in the network is checked later by the validation gate (HLD MK3).
    """

    intervention_type: InterventionType
    target_element_id: ElementId
    params: InterventionParams = Field(default_factory=dict, validate_default=True)

    @field_validator("params", mode="before")
    @classmethod
    def _parse_params(cls, value: Any, info: ValidationInfo) -> DomainModel:
        intervention_type = info.data.get("intervention_type")
        if intervention_type is None:
            raise ValueError("params cannot be checked without a valid interventionType")
        return PARAMS_MODEL[intervention_type].model_validate(value)

    def to_intervention(self, intervention_id: str) -> Intervention:
        """Return the domain model with the id the server created."""
        return Intervention(
            intervention_id=intervention_id,
            intervention_type=self.intervention_type,
            target_element_id=self.target_element_id,
            params=self.params,
        )

"""Demand models: TimeRange, DemandProfile.

HLD Figure 4 "Talep Profili" (demand/od_matrix.json, trips.xml, routes.rou.xml)
and Analysis Report §4.3 (DemandProfile). Demand is prepared once per time
range; the default is the morning peak 07:00-09:00 (R7).
"""

from __future__ import annotations

from datetime import time
from typing import Annotated

from pydantic import Field, StringConstraints, model_validator

from auris.domain.base import DomainModel, UtcDatetime

DEFAULT_START = time(7, 0)
DEFAULT_END = time(9, 0)
DEFAULT_TIME_PROFILE = "Peak Hour"

# A plain file name inside the demand folder: no folders, no "..".
FileName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.-]*$")]


class TimeRange(DomainModel):
    """Simulated part of the day, local clock time, for example 07:00-09:00 (R7).

    Times have no time zone: they are clock times of the simulated day, not
    points in time. JSON form: {"start": "07:00:00", "end": "09:00:00"}.
    """

    start: time = DEFAULT_START
    end: time = DEFAULT_END

    @model_validator(mode="after")
    def _check(self) -> TimeRange:
        if self.start.tzinfo is not None or self.end.tzinfo is not None:
            raise ValueError("start and end are clock times without a time zone")
        if self.start >= self.end:
            raise ValueError(f"start {self.start} must be before end {self.end}")
        return self


class DemandProfile(DomainModel):
    """Demand prepared for one time range (Analysis Report §4.3).

    ``od_matrix_ref``, ``trips_file`` and ``routes_file`` are file names in the
    demand folder (DataLayout.demand_dir()); the stores build the paths.
    """

    time_profile: str = Field(default=DEFAULT_TIME_PROFILE, min_length=1)
    time_range: TimeRange = Field(default_factory=TimeRange)
    generated_at: UtcDatetime
    od_matrix_ref: FileName = "od_matrix.json"
    trips_file: FileName = "trips.xml"
    routes_file: FileName = "routes.rou.xml"

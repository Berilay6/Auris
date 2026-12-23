"""Result endpoints `/api/results` (SCRUM-29; HLD §3.6.1, R8, R9, R10).

The body is the domain model ``MetricResult``.

STUB: answers with fixed samples (``auris.api.samples``).
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import Field

from auris.api import samples
from auris.api.error_handlers import ApiError
from auris.api.routes.jobs import JobIdPath
from auris.api.schemas.errors import (
    ERR_BASELINE_NOT_READY,
    ERR_INVALID_REQUEST,
    ERR_JOB_FAILED,
    ERR_JOB_NOT_FOUND,
    ERR_RESULT_NOT_READY,
    error_responses,
)
from auris.domain import MetricResult, TimeRange

router = APIRouter(prefix="/api/results", tags=["results"])

RESULT_ERRORS = (ERR_INVALID_REQUEST, ERR_JOB_NOT_FOUND, ERR_RESULT_NOT_READY, ERR_JOB_FAILED)


class BaselineQuery(TimeRange):
    """`?start=07:00&end=09:00`, checked like every TimeRange. Without ``sample`` it is one."""

    sample: Literal["BASELINE_NOT_READY"] | None = Field(
        default=None, description="TEMPORARY, stub only: answer with this error instead."
    )


# Must stay above "/{jobId}", or "baseline" is read as a job id.
@router.get(
    "/baseline",
    response_model=MetricResult,
    responses=error_responses(ERR_INVALID_REQUEST, ERR_BASELINE_NOT_READY),
    summary="Read the baseline result of a time range",
)
def get_baseline_result(query: Annotated[BaselineQuery, Query()]) -> dict[str, object]:
    if query.sample is not None:
        raise ApiError(query.sample)
    return samples.sample_baseline(TimeRange(start=query.start, end=query.end)).to_json_dict()


@router.get(
    "/{jobId}",
    response_model=MetricResult,
    responses=error_responses(*RESULT_ERRORS),
    summary="Read the result of a completed job",
)
def get_result(job_id: JobIdPath) -> dict[str, object]:
    samples.raise_sample_error(samples.JOB_ERROR_IDS, job_id, RESULT_ERRORS)
    return samples.sample_result(job_id).to_json_dict()

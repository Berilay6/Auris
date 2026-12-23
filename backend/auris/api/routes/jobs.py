"""`GET /api/jobs/{jobId}`: state of a simulation job (SCRUM-29; HLD Figure 5, R6).

STUB: answers with fixed samples (``auris.api.samples``).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Path

from auris.api import samples
from auris.api.schemas.errors import ERR_INVALID_REQUEST, ERR_JOB_NOT_FOUND, error_responses
from auris.api.schemas.job import JobStatusResponse
from auris.domain import UuidStr

router = APIRouter(prefix="/api/jobs", tags=["simulation"])

# Also used by routes/results.py.
JobIdPath = Annotated[
    UuidStr,
    Path(
        alias="jobId",
        openapi_examples={
            "completed": {"value": samples.COMPLETED_JOB_ID},
            "pending": {"value": samples.PENDING_JOB_ID},
            "running": {"value": samples.RUNNING_JOB_ID},
            "failed": {"value": samples.FAILED_JOB_ID},
        },
    ),
]

JOB_ERRORS = (ERR_INVALID_REQUEST, ERR_JOB_NOT_FOUND)


@router.get(
    "/{jobId}",
    response_model=JobStatusResponse,
    responses=error_responses(*JOB_ERRORS),
    summary="Read the state of a job",
)
def get_job(job_id: JobIdPath) -> dict[str, object]:
    samples.raise_sample_error(samples.JOB_ERROR_IDS, job_id, JOB_ERRORS)
    return JobStatusResponse.from_job(samples.sample_job(job_id)).to_json_dict()

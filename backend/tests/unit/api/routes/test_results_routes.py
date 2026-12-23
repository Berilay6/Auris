"""Unit tests for the stub result endpoints in auris.api.routes.results (SCRUM-29)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from auris.api import samples
from auris.api.main import create_app
from auris.api.schemas.errors import ERROR_CATALOG

BASELINE = "/api/results/baseline"


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_result_of_a_completed_job(client: TestClient) -> None:
    response = client.get(f"/api/results/{samples.COMPLETED_JOB_ID}")
    assert response.status_code == 200
    data = response.json()
    assert data == samples.sample_result().to_json_dict()
    assert None not in (data["speedMap"], data["queueLengthMap"], data["comparison"])


def test_baseline_uses_the_morning_peak_by_default(client: TestClient) -> None:
    response = client.get(BASELINE)
    assert response.status_code == 200
    data = response.json()
    assert data == samples.sample_baseline().to_json_dict()
    assert data["timeRange"] == {"start": "07:00:00", "end": "09:00:00"}
    # null, not left out: the UI must be able to tell "not calculated" from 0
    assert data["comparison"] is None and data["queueLengthMap"] is None


def test_baseline_of_another_time_range(client: TestClient) -> None:
    response = client.get(BASELINE, params={"start": "11:00", "end": "13:00"})
    assert response.status_code == 200
    assert response.json()["timeRange"] == {"start": "11:00:00", "end": "13:00:00"}


def test_baseline_is_also_served_by_its_job_id(client: TestClient) -> None:
    by_id = client.get(f"/api/results/{samples.BASELINE_JOB_ID}")
    assert by_id.json() == client.get(BASELINE).json()


@pytest.mark.parametrize(("job_id", "code"), sorted(samples.JOB_ERROR_IDS.items()))
def test_jobs_without_a_result(client: TestClient, job_id: str, code: str) -> None:
    response = client.get(f"/api/results/{job_id}")
    assert response.status_code == ERROR_CATALOG[code].status
    assert response.json()["code"] == code


def test_missing_baseline_sample(client: TestClient) -> None:
    response = client.get(BASELINE, params={"sample": "BASELINE_NOT_READY"})
    assert response.status_code == 404
    assert response.json()["code"] == "BASELINE_NOT_READY"


@pytest.mark.parametrize(
    ("path", "reason"),
    [
        (f"{BASELINE}?start=22:00&end=00:00", "query: start 22:00:00 must be before end 00:00:00"),
        (f"{BASELINE}?start=morning", "start: "),
        (f"{BASELINE}?range=peak_am", "range: "),
        (f"{BASELINE}?sample=OTHER", "sample: "),
        ("/api/results/1", "jobId: id is not a UUID"),
    ],
)
def test_bad_request(client: TestClient, path: str, reason: str) -> None:
    response = client.get(path)
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_REQUEST"
    assert response.json()["message"].startswith(reason)

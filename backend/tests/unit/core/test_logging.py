"""Unit tests for the job logger in auris.core.logging (SCRUM-24)."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator

import pytest

from auris.core.logging import JsonFormatter, get_job_logger

LOGGER_NAME = "auris.test.joblog"
JOB_ID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"


class _ListHandler(logging.Handler):
    """Keeps log records in a list so the test can format them."""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def records() -> Iterator[list[logging.LogRecord]]:
    handler = _ListHandler()
    logger = logging.getLogger(LOGGER_NAME)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    yield handler.records
    logger.removeHandler(handler)


def _json(record: logging.LogRecord) -> dict:
    return json.loads(JsonFormatter().format(record))


# A job logger adds the job id as its own JSON field; the other fields stay the same.
def test_job_id_is_written(records: list[logging.LogRecord]) -> None:
    get_job_logger(LOGGER_NAME, JOB_ID).info("sumo finished in %.1f s", 3.1)
    payload = _json(records[0])
    assert payload["job_id"] == JOB_ID
    assert payload["msg"] == "sumo finished in 3.1 s"
    assert set(payload) == {"ts", "level", "logger", "msg", "job_id"}


# Normal log lines do not get a job_id field.
def test_plain_logger_has_no_job_id(records: list[logging.LogRecord]) -> None:
    logging.getLogger(LOGGER_NAME).info("plain line")
    assert set(_json(records[0])) == {"ts", "level", "logger", "msg"}


# A job logger without a job (job_id=None) also writes no job_id field.
def test_job_logger_without_job(records: list[logging.LogRecord]) -> None:
    get_job_logger(LOGGER_NAME, None).info("no job")
    assert "job_id" not in _json(records[0])

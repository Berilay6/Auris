"""Basit yapılandırılmış (JSON) loglama."""

import json
import logging
import sys
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        job_id = getattr(record, "job_id", None)
        if job_id is not None:
            payload["job_id"] = job_id
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def setup_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)


def get_job_logger(name: str, job_id: str | None) -> logging.LoggerAdapter:
    """Return a logger that adds `job_id` to every log record (HLD §3.6.3).

    JsonFormatter writes it as the "job_id" field. Only the job id is added:
    never put user data such as names or IP addresses here (KVKK, HLD §3.5.4).
    """
    return logging.LoggerAdapter(logging.getLogger(name), {"job_id": job_id})

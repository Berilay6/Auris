# backend/auris/core

Code: `backend/auris/core/config.py`, `backend/auris/core/logging.py` ·
Architecture decision: HLD §3.6.3 (log correlation), §3.5.4 (KVKK)

## Rules

- `SIMULATION_TIMEOUT_SECONDS` lives in `Settings` (default 180, must be
  greater than 0; a wrong value stops the start-up). Read it with
  `get_settings()` when it is needed, so a new `.env` value needs no code
  change.
- Log lines that belong to a job use `get_job_logger(name, job_id)`. It adds
  a `job_id` field to the JSON log. Add only the job id: never put user data
  such as names or IP addresses into log lines (KVKK, HLD §3.5.4).

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-12-06 | SCRUM-24 | `SIMULATION_TIMEOUT_SECONDS` added to `Settings` (default 180, must be > 0) | Kaan |
| 2026-12-06 | SCRUM-24 | Job log lines carry `job_id` via `get_job_logger`; no user data in logs | Kaan |

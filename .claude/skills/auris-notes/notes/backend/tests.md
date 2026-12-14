# Backend tests

Code: `backend/tests/`, `backend/pyproject.toml` (`[tool.pytest.ini_options]`),
the `auris-tests` service in `docker-compose.yml` · Architecture decision:
HLD R16 (Docker portability)

## Rules

- Run tests only in Docker with the `auris-tests` service:
  `docker compose run --rm auris-tests [pytest args]`. Never ask a teammate to
  install Python, pytest or SUMO on their computer. Rebuild the image
  (`docker compose build auris-backend`) only when `backend/requirements/`
  changes.
- Never copy tests into an image. `auris-tests` bind-mounts `backend/`; the
  production images contain only `auris/`.
- Every new or changed module under `backend/auris/` gets unit tests in
  `backend/tests/unit/<module>/test_<file>.py`, mirroring the code tree. Give
  every `test_*.py` file a unique basename across `backend/tests/` (for example
  `test_network_routes.py` next to `domain/test_network.py`), because test
  folders have no `__init__.py` and pytest refuses duplicate module names.
- A test that joins two parts (API ↔ storage, worker ↔ SUMO, parser ↔ real
  SUMO output) goes in `backend/tests/integration/` and is marked
  `@pytest.mark.integration`. Unit-only run: `-m "not integration"`.
- Tests that write data use the `auris_data_dir` fixture or `tmp_path`. Never
  write to the real `auris-data/`; `base_network/` is mounted read-only.
- Tests are offline (the container has no network) and deterministic: SUMO
  runs use a fixed seed. Small sample inputs live in `backend/tests/fixtures/`.
- Every acceptance criterion (`Bitti sayılır`) of a task maps to a test or to
  a written manual check in the task's handoff note.
- Before a task is handed over, the full suite and
  `docker compose run --rm --entrypoint ruff auris-tests check --no-cache .`
  pass.
- Unit tests of SUMO code never start real SUMO. `run_tool()` tests replace
  `auris.sumo.cli._tool_command` with `tests/fixtures/fake_sumo_tool.py`;
  wrapper tests replace `auris.sumo.tools.run_tool`. Real SUMO runs only in
  `integration` tests (for example `tests/integration/test_sumo_chain.py`
  with `tests/fixtures/trips-10min.sample.xml`: 500 trips, 07:00–07:10,
  seed 42).

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-11-29 | SCRUM-23 | Tests run in Docker via the `auris-tests` service (profile `test`, bind-mounted `backend/`, no network) | Beril |
| 2026-11-29 | SCRUM-23 | Unit tests mirror `backend/auris/`; integration tests in `tests/integration/` with the `integration` marker | Beril |
| 2026-11-29 | SCRUM-23 | Each acceptance criterion maps to a test or a manual check in the handoff note | Beril |
| 2026-12-06 | SCRUM-24 | Unit tests use the fake SUMO tool; real SUMO only in integration tests | Kaan |
| 2026-12-14 | SCRUM-31 | `test_*.py` files must have unique basenames across `backend/tests/` (no `__init__.py` in test sub-folders) | Yankı |

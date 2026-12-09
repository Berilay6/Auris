# backend/auris/storage

Code: `backend/auris/storage/` · Architecture decision: HLD MK5

Auris has no database. All persistent data is stored as files under the data
root (`AURIS_DATA_DIR`: `/data` in Docker, `./auris-data` locally).

    base_network/      base network (read-only in the worker container)
    demand/            demand data
    scenarios/<id>/    scenario files
    jobs/<id>/         job data and status
    results/<id>/      simulation output

## Rules

- Get every data path from `auris.storage.layout.DataLayout`. Never join paths
  to the data root by hand. Never read `AURIS_DATA_DIR` directly.
- Store classes take a `DataLayout` in their constructor. Tests pass
  `DataLayout(tmp_path)` and never touch the real data folder.
- Scenario and job ids are lowercase UUID strings made with `str(uuid.uuid4())`.
  Do not add other id formats and do not loosen the id check in `layout.py`.
  Keep human-readable names in a `name` field inside the JSON file.
- Write every file under the data root with `atomic_write_json`,
  `atomic_write_text` or `atomic_write_bytes` from `auris.storage.atomic`.
  Never use `open(path, "w")`, `Path.write_text` or `json.dump` there.
  Reading files in the normal way is fine.
- One exception: `auris.sumo.cli.run_tool()` writes SUMO tool logs
  (`jobs/<id>/logs/<tool>.log`) live while the tool runs, so they are not
  atomic. No other code may use this exception.
- Second exception: `auris.cli.bootstrap_network` (SCRUM-5) writes the OSM
  meta file with `Path.write_text`. It is an offline tool that is run by hand
  once and is not part of the running system, so the change is not needed now.
  Do not copy this pattern into new code. If this tool is changed for another
  reason, switch it to `atomic_write_json`.
- `DataLayout` only builds paths. It never creates folders.
  `atomic_write_*` creates missing parent folders.
- JSON must not contain NaN or Infinity (`allow_nan=False`). Replace these
  values with `None` before writing.
- `InvalidIdError` is a `ValueError`. Catch it at the API layer and return
  HTTP 400. Return HTTP 404 when the file does not exist.
- When listing data folders, ignore names that start with "." or end with
  ".tmp". These are temporary files of an atomic write.
- `base_network/` is mounted read-only in the worker container. Do not write to it there.
- Do not add database or ORM dependencies.
- Run the tests from `backend/`: `python -m pytest tests/unit/storage`.
  On Windows, 2 skipped tests are expected (symlinks, POSIX file modes).
- Scenario, job and result files hold domain models (`notes/backend/domain.md`):
  `scenarios/<id>/scenario.json`, `jobs/<id>/job.json`,
  `results/<jobId>/metrics.json`. Take the names from `SCENARIO_FILE`,
  `JOB_FILE`, `METRICS_FILE` in `auris.domain`. Write `model.to_json_dict()`
  and read with `Model.model_validate(...)`.

Example:

    layout = DataLayout.from_env()
    path = layout.job_dir(job.job_id) / JOB_FILE
    atomic_write_json(path, transition(job, JobStatus.RUNNING).to_json_dict())
    job = SimulationJob.model_validate(json.loads(path.read_text(encoding="utf-8")))

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-11-19 | SCRUM-11 | Scenario and job ids are lowercase UUIDs | Kaan |
| 2026-11-19 | SCRUM-11 | Data paths come only from `DataLayout` | Kaan |
| 2026-11-19 | SCRUM-11 | Data files are written only with `atomic_write_*` | Kaan |
| 2026-11-19 | SCRUM-11 | No NaN or Infinity in JSON (`allow_nan=False`) | Kaan |
| 2026-11-19 | SCRUM-11 | All result files are stored gzip-compressed (`.gz`) | Kaan |
| 2026-11-19 | SCRUM-11 | Removed: All result files are stored gzip-compressed (test entry, not a real decision) | Kaan |
| 2026-12-06 | SCRUM-24 | Exception: SUMO tool logs (`jobs/<id>/logs/<tool>.log`) are written live by `run_tool()`, not with `atomic_write_*` | Kaan |
| 2026-12-06 | SCRUM-5 | Exception: `bootstrap_network` keeps `write_text` for its meta file (offline tool, not used by the running system) | Kaan |
| 2026-12-09 | SCRUM-25 | Scenario, job and result files are `scenario.json`, `job.json`, `metrics.json`, holding domain models; names from `auris.domain` constants | Beril |
| 2026-12-09 | SCRUM-25 | Correction: the example used `jobs/<id>/status.json` with `"running"`; the job file is `job.json` and statuses are upper case (`RUNNING`) | Beril |

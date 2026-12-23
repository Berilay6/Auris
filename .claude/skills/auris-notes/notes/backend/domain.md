# backend/auris/domain

Code: `backend/auris/domain/`, `config/interventions.yaml` · Architecture
decision: HLD §3.4.3 (Figure 4), §3.6.1 (Figure 5), §3.5.3, §3.5.5,
Analysis Report §4.3

The domain models are in-memory Pydantic v2 entities (HLD MK5: no database,
no ORM). Stores, API schemas and the worker all use them.

## Rules

- Every domain model inherits `DomainModel` (`auris/domain/base.py`). Write
  to files and API responses only with `model.to_json_dict()`; read with
  `Model.model_validate(data)`. JSON keys are camelCase, Python attributes
  snake_case. Never build these JSON dicts by hand.
- Class names follow Jira and HLD Figure 4 (`BaseNetwork`, `MetricResult`,
  one `Scenario` class with `scenarioType`). Field names follow Analysis
  Report §4.3 where they do not conflict. Job times are `createdAt`,
  `startedAt`, `finishedAt`. Write any new difference from the reports in the
  task's handoff note (HLD §5).
- Points in time use `UtcDatetime`: a time zone is required, the value is
  stored in UTC and written as `...Z`. `TimeRange.start`/`end` are clock
  times without a zone; the default is 07:00–09:00 (R7).
- Scenario, job, intervention and alert ids are `UuidStr` (lowercase
  `str(uuid.uuid4())`). SUMO edge and node ids are `ElementId` strings; never
  convert them to numbers.
- Speeds in the domain are km/h. Convert with `kmh_to_ms` / `ms_to_kmh` only
  where SUMO files are read or written.
- Change a job's status only with `transition()`. Allowed moves are exactly
  HLD Figure 5: PENDING→RUNNING, RUNNING→COMPLETED, RUNNING→FAILED. There is
  no PENDING→FAILED: a waiting job stays PENDING and is queued again from its
  `job.json` (HLD §3.7.2). `transition()` sets `startedAt` and `finishedAt`;
  FAILED needs a `JobError` (UPPER_SNAKE `code`, `message` without user data).
- A request refused by the validation gate (HTTP 400) is not a job status:
  no job is created.
- A job keeps an audit copy taken at creation: `interventions`, `timeRange`,
  `baseNetworkSha256` (HLD §3.5.5). Never change this copy afterwards.
- Only a COMPLETED job has a result, and at most one. Check with
  `ensure_result_allowed()` before storing or serving `metrics.json`. A
  density with no data is `null`, never 0.
- A BASELINE scenario never has interventions. The intervention list of an
  INTERVENTION scenario may be empty: it is the S2 cart before the first add
  and after the last remove.
- Intervention types are the closed list of six R3 names. Each type has its
  own parameter model (`PARAMS_MODEL`). A road closure is
  `LANE_CLOSURE_OR_ADDITION` with `laneCount: 0`. No intervention may produce
  a `DEAD_END` junction.
- `JunctionType.DEAD_END` is for open ends: where the pilot boundary cuts an
  avenue, and ends left by a road closure on a working copy.
- Numeric limits of intervention parameters live only in
  `config/interventions.yaml` (snake_case keys), read with `get_limits()`.
  Never hard-code a limit. Tests change it through `AURIS_CONFIG_DIR` and call
  `get_settings.cache_clear()` and `get_limits.cache_clear()`.
- The domain checks only what it can see without the network. The validation
  gate (HLD MK3) checks the rest: the target exists and is an edge or node as
  `TARGET_KIND` says, the target junction type, speed per road type, isolated
  nodes after a closure, a new lane count that differs from the current one.
- Domain code never reads or writes data files and never builds paths; the
  stores do. File names come from `SCENARIO_FILE`, `JOB_FILE`, `METRICS_FILE`
  in `auris.domain`.
- `MetricResult.time_range` is required. Copy it from the job
  (`job.time_range`), because job records are cleaned up while results stay.
- In `MetricResult`, a metric that was not calculated is `null` as a whole
  (`queueLengthMap: null`); an element without data is `null` inside the map.
  Never write 0 for missing data. `densityMap` is always a map.
- Compare a result only with the baseline of the same time range; without one,
  `comparison` is `null`. Every time range the UI offers needs its own baseline
  run (differs from the HLD: one baseline at setup). A `TimeRange` never
  crosses midnight: 22:00–00:00 is refused.

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-12-09 | SCRUM-25 | All models inherit `DomainModel`; JSON camelCase via `to_json_dict()`, Python snake_case | Beril |
| 2026-12-09 | SCRUM-25 | Class names from Jira/HLD Figure 4 (`BaseNetwork`, `MetricResult`, one `Scenario` + `scenarioType`); fields from Analysis Report §4.3; job times `createdAt`/`startedAt`/`finishedAt` | Beril |
| 2026-12-09 | SCRUM-25 | Times are UTC with a zone, written `...Z`; `TimeRange` is zone-less clock time, default 07:00–09:00 | Beril |
| 2026-12-09 | SCRUM-25 | Domain ids are lowercase UUIDs; SUMO element ids stay strings | Beril |
| 2026-12-09 | SCRUM-25 | Speed unit in the domain is km/h; m/s only at the SUMO boundary | Beril |
| 2026-12-09 | SCRUM-25 | Job states exactly HLD Figure 5, no PENDING→FAILED; waiting jobs are re-queued from `job.json`; only `transition()` changes status and timestamps | Beril |
| 2026-12-09 | SCRUM-25 | Jobs keep an audit copy (interventions, time range, base network sha256) | Beril |
| 2026-12-09 | SCRUM-25 | Result only for a COMPLETED job (`ensure_result_allowed()`); missing density is `null` | Beril |
| 2026-12-09 | SCRUM-25 | BASELINE has no interventions; an INTERVENTION scenario may be empty (S2 cart) | Beril |
| 2026-12-09 | SCRUM-25 | Road closure = `LANE_CLOSURE_OR_ADDITION` with `laneCount: 0` (Specification F2/F3) | Beril |
| 2026-12-09 | SCRUM-25 | `DEAD_END` added to `JunctionType` (pilot boundary ends, closures); never an intervention target type | Beril |
| 2026-12-09 | SCRUM-25 | Limits in `config/interventions.yaml`: lanes 1–6, speed 10–120 km/h, junction types TRAFFIC_LIGHT/PRIORITY/ROUNDABOUT, road types primary/secondary/residential | Beril |
| 2026-12-09 | SCRUM-25 | Checks that need the network belong to the validation gate (HLD MK3), not the domain | Beril |
| 2026-12-23 | SCRUM-29 | `MetricResult` has all HLD metrics, `comparison`, `warnings` and a required `timeRange` copied from the job | Kaan |
| 2026-12-23 | SCRUM-29 | A metric that was not calculated is `null`, never 0 or an empty map | Kaan |
| 2026-12-23 | SCRUM-29 | Baseline per time range instead of one at setup (differs from the HLD); time ranges stay within one day | Kaan |

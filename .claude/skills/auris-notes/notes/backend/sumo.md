# SUMO installation and runs

Code: `backend/Dockerfile.api`, `backend/Dockerfile.worker`,
`backend/requirements/`, `backend/auris/sumo/`, `config/sumo/`,
`scripts/manual_sumo_run.sh` · Architecture decision: HLD MK1 (SUMO as a
subprocess), R13 (run time), R16 (Docker portability)

## Rules

- The team SUMO version is **1.28.0** everywhere: pip `eclipse-sumo==1.28.0`
  in the images and in `requirements/bootstrap.txt`, `sumolib==1.28.0` in
  `requirements/base.txt` and `bootstrap.txt`. Never install SUMO from apt
  (Debian ships 1.15). Change the version in all places at once and then
  regenerate `base.net.xml`.
- `requirements/base.txt` goes into both images (api and worker). After a
  change, rebuild both: `docker compose build auris-backend auris-worker`.
  `PyYAML==6.0.3` is in `base.txt` (config files are read at run time) with
  the same pin as `bootstrap.txt`.
- The `base` stage of `Dockerfile.api` and `Dockerfile.worker` must be
  identical. Change both in the same commit and check with a diff.
- Set `SUMO_HOME`, `PROJ_LIB` and `PROJ_DATA` in the base stage to the pip
  package paths (`/usr/local/lib/python3.11/site-packages/sumo`,
  `.../sumo/data/proj`). Without `PROJ_*`, tools that call
  `$SUMO_HOME/bin/<app>` directly (randomTrips, duarouter) print
  "Cannot find proj.db".
- Never set `SUMO_HOME`, `PROJ_LIB` or `PROJ_DATA` in `docker-compose.yml`.
  A value there overrides the image and can point to a folder that does not
  exist. The only source of these paths is the base stage of the Dockerfiles.
- SUMO resolves a relative output path in an additional file (for example
  `edgedata.add.xml`) against the folder of that file, and `/config` is
  read-only in the containers. Copy `edgedata.add.xml` into `jobs/<id>/` and
  render `sumo.sumocfg` there before a run. All run output stays in the job
  folder.
- Measure R13 run times in a container limited with `--cpus 4 --memory 8g`
  (HLD reference machine) and write the machine info next to the numbers.
- Runs use a fixed seed (`42` unless a scenario sets another one). Two runs
  with the same inputs must give identical `edgedata-output.xml` and
  `routes.rou.xml`, apart from the header comment.
- Every SUMO call of the running system goes through the wrappers in
  `auris.sumo.tools` (`netconvert`, `od2trips`, `duarouter`, `sumo`), which
  call `auris.sumo.cli.run_tool()`. Never start a SUMO tool with `subprocess`
  directly, and never use `shell=True` or `os.system` in `backend/auris/`
  (`tests/unit/test_no_shell_calls.py` checks this). Only the offline
  base-network bootstrap tools (`auris.network.bootstrap`,
  `auris.cli.bootstrap_network`, `auris.cli.build_base_network`) keep their own calls
  (`run_netconvert`, `--version`, `sumo-gui`).
- The tool list in `run_tool()` is closed: `netconvert`, `od2trips`,
  `duarouter`, `sumo`. Do not add `randomTrips` (prototype only, SCRUM-7) or
  `sumo-gui` (needs a screen).
- A tool runs inside its work folder, which must be inside the data root and
  outside `base_network/`. Every argument part that contains `/`, `\` or `..`
  must point into the work folder, `base_network/` or the config folder;
  anything else is refused before the tool starts. Write protection of
  `base_network/` and `/config` comes from the read-only Docker mounts, not
  from the adaptor. Config file contents are not checked, so only our code
  writes config files, never user input.
- Wrappers add the tool's default config file from `config/sumo/` with `-c`;
  `config=None` turns it off. A missing or empty config file raises
  `SumoConfigError` before the tool starts. `duarouter.duarcfg` and
  `od2trips.od2tcfg` stay empty until the demand task fills them; pass
  `config=None` until then. `netconvert` has no default config file:
  `netconvert.netccfg` writes into `base_network/` and is only for
  `build_base_network`. `sumo` always gets the job's rendered `sumo.sumocfg`.
- Time limits: `duarouter` and `sumo` use `SIMULATION_TIMEOUT_SECONDS`
  (default 180 s); `netconvert` and `od2trips` use 60 s (constants in
  `auris/sumo/tools.py`). One job (duarouter + sumo) must finish within
  `SIMULATION_TIMEOUT_SECONDS` (HLD TH4): the worker passes the remaining time
  as `timeout=`. The default 180 is written in `.env.example`,
  `docker-compose.yml` and `auris/core/config.py`; change all three in the
  same commit.
- At the time limit the tool gets SIGTERM, then SIGKILL after 5 s. Files in
  the work folder that it created or changed are deleted; `logs/` is kept.
  A non-zero exit code raises `SubprocessFailed` and is never retried. Both
  errors are `SumoToolError`.
- Tool output (stdout and stderr together) goes to
  `jobs/<id>/logs/<tool>.log`; each run is appended with a header line. The
  `sumo.sumocfg` template has no `<log>` entry; do not add it back.
- The simulation window is 07:00–09:00, written as seconds since midnight
  (`begin=25200`, `end=32400`, R7 peak). `edgedata.add.xml` has no own
  begin/end and follows the window in `sumo.sumocfg`.
- Edge data is written every 300 s (`period="300"` in `edgedata.add.xml`):
  24 intervals for the default 07:00–09:00 window. Code reads the intervals
  from the output file and never hard-codes 24 or 300 (the window is
  selectable, R7; see `analysis.md`).
- `time-to-teleport` stays at 300 s (SUMO default). The teleport count in
  `statistics.xml` is a quality signal for a run; never turn teleports off.
- There is no warm-up yet: the network is empty at 07:00. When the real
  demand model (R2) is added, start the simulation 15 min earlier (06:45) and
  keep measuring from 07:00.
- `scripts/manual_sumo_run.sh` is the SCRUM-7 prototype (random demand). Keep
  it until the worker runner (`backend/auris/simulation/runner.py`) runs a full
  job, then delete it and update `docs/data-layout.md` §3.

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-11-29 | SCRUM-13 / SCRUM-14 | Team SUMO version 1.28.0 from pip in all images and requirements (A2, A4) | Beril |
| 2026-11-29 | SCRUM-14 | `base` stage of the api and worker images stays identical | Beril |
| 2026-11-29 | SCRUM-14 | `PROJ_LIB` / `PROJ_DATA` set in the base stage | Beril |
| 2026-11-29 | SCRUM-7 | `edgedata.add.xml` is copied into the job folder before each run (C1) | Beril |
| 2026-11-29 | SCRUM-7 | R13 measurements run with `--cpus 4 --memory 8g` (C6) | Beril |
| 2026-11-29 | SCRUM-7 | Fixed seed 42; identical inputs give identical outputs (B5) | Beril |
| 2026-11-30 | SCRUM-15 | Removed the old apt path `SUMO_HOME: /usr/share/sumo` from compose; SUMO paths come only from the image | Kaan |
| 2026-12-06 | SCRUM-24 | All SUMO calls of the running system go through `auris.sumo.tools` / `run_tool()`; `build_base_network` stays outside | Kaan |
| 2026-12-06 | SCRUM-24 | Closed tool list: netconvert, od2trips, duarouter, sumo (no randomTrips, no sumo-gui) | Kaan |
| 2026-12-06 | SCRUM-24 | Argument paths must stay in the work folder, `base_network/` or the config folder; write protection comes from Docker | Kaan |
| 2026-12-06 | SCRUM-24 | Wrappers use default config files, `config=None` turns them off, empty config is refused; netconvert has no default | Kaan |
| 2026-12-06 | SCRUM-24 | Time limits: duarouter/sumo `SIMULATION_TIMEOUT_SECONDS`, netconvert/od2trips 60 s; the job total stays within the limit | Kaan |
| 2026-12-06 | SCRUM-24 | On timeout: SIGTERM, SIGKILL after 5 s, new and changed files deleted, logs kept; failures are not retried | Kaan |
| 2026-12-06 | SCRUM-24 | Tool logs in `jobs/<id>/logs/<tool>.log`; `<log>` removed from the sumocfg template | Kaan |
| 2026-11-29 | SCRUM-7 | Simulation window 07:00–09:00 = 25200–32400 s (B2) | Beril |
| 2026-11-29 | SCRUM-7 | Edge data period 300 s, 24 intervals (B4) | Beril |
| 2026-11-29 | SCRUM-7 | `time-to-teleport=300`; teleports are counted, not disabled (B8) | Beril |
| 2026-11-29 | SCRUM-7 | 15 min warm-up added together with R2, not before (C5) | Beril |
| 2026-11-29 | SCRUM-7 | `manual_sumo_run.sh` stays until `simulation/runner.py` exists (C2) | Beril |
| 2026-12-06 | SCRUM-7 | Moved: the five rows above (B2, B4, B8, C2, C5) came from `docs/open-decisions-scrum-7.md`, which was then deleted | Kaan |
| 2026-12-09 | SCRUM-25 | `PyYAML==6.0.3` added to `base.txt`; a `base.txt` change rebuilds both the api and worker images | Beril |
| 2026-12-13 | SCRUM-35 | Correction: B4 (period 300 s, 24 intervals) stays, but no code relies on 24 intervals; the parser reads them from the file (R7 window is selectable) | Beril |
| 2026-12-14 | SCRUM-30 | Clarified offline base-network exception in SUMO calls to include `auris.network.bootstrap` and `cli.bootstrap_network` | Yankı |

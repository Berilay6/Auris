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

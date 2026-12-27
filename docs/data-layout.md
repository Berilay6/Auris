# Data layout and manual SUMO run

How AURIS stores its data (HLD MK5, §3.4.4) and how to run SUMO by hand on
the pilot network (SCRUM-7). The coding rules for the data folder are in
`.claude/skills/auris-notes/notes/backend/storage.md`.

## 1. Data root

All persistent data lives under one folder, the data root:
`AURIS_DATA_DIR` (`/data` in Docker, `./auris-data` locally). There is no
database. Code gets every path from `auris.storage.layout.DataLayout`.

| Folder | Written by | Content |
|---|---|---|
| `base_network/` | bootstrap commands only (read-only for the worker) | `midtown_east.osm`, `base.net.xml`, `manifest.json` and `*.meta.json` |
| `demand/` | demand preparation (AS4): `scripts/scrum8_explore.py` downloads `sources/`, `python -m auris.cli.prepare_demand` writes `counts_clean.*`, `python -m auris.cli.build_volume_profile` writes `volume_profile.json` | `sources/atvc_pilot_raw.csv` (raw NYC DOT counts), `counts_clean.csv` + `counts_clean.meta.json` (cleaned counts matched to edges), `volume_profile.json` (hourly volume per edge); later OD matrix, trips, routes for the baseline |
| `scenarios/<id>/` | backend: `ScenarioStore` writes `scenario.json`, `CopyManager` writes and deletes `modified.net.xml` | `scenario.json`, `modified.net.xml` |
| `jobs/<id>/` | backend creates `job.json` (PENDING) when it queues a run; from then on the worker | `job.json` (status, audit copy), inputs, logs, raw SUMO output |
| `results/<id>/` | backend / analysis | `metrics.json` sent to the client |

The active scenario (the one the user has opened) is not stored in a file: it
is kept in the backend's memory, so after a restart the base map is shown.
`auris.storage.scenario_store.ScenarioStore` and `auris.storage.job_store.JobStore`
read and write `scenario.json` and `job.json` (SCRUM-26).

`counts_clean.csv` has one row per count point, direction and 15-minute
interval: `edgeId, segmentId, direction, date, hour, minute, volume,
matchDistanceM` (`volume` = vehicles in those 15 minutes). The meta file
names the raw file and its SHA-256, the `base.net.xml` SHA-256, the settings,
how many rows each cleaning rule dropped and which edge each count point got
(SCRUM-28). Both files are written again on every run; the raw file is never
changed.

`volume_profile.json` (SCRUM-34) gives, for every counted edge, the mean
volume in **vehicles per hour** for the hours 0-23 (local NYC time) in three
profiles: `all`, `weekday` (Monday-Friday) and `weekend` (Saturday, Sunday).
Each profile has 24 `volume` values (`null` = not counted), `sampleDays` (how
many point-days the hour comes from) and `estimated` (`true` when a 15-minute
slot had no data and was filled with the mean of the other slots of that
hour). An hourly volume is the sum of the 4 slot means; count points on one
edge are averaged, not added. `meta` names `counts_clean.csv` and its SHA-256,
the raw and `base.net.xml` SHA-256 from `counts_clean.meta.json`, the method
and the 07:00-09:00 top 5 edges (`peakSummary`). Read it with
`auris.demand.volume_profile.load_volume_profile()`;
`volume_for_range(edge, start, end)` sums the hours `start` to `end - 1` and
returns `None` for an edge or hour without counts; with
`allow_estimated=False` it also returns `None` when an hour of the range is
estimated. Each `peakSummary` entry has `estimated` and `minSampleDays`, so a
value that rests on few measurements is visible. Only 16 of the 101 edges
have counts.

    docker compose run --rm --no-deps auris-backend python -m auris.cli.prepare_demand
    docker compose run --rm --no-deps auris-backend python -m auris.cli.build_volume_profile

Ids are lowercase UUIDs. Files whose names start with `.` or end with `.tmp`
are unfinished atomic writes and must be ignored.

Only `base_network/*.osm`, `base.net.xml`, `manifest.json` and `*.meta.json`
files are in Git. Everything else under `auris-data/` is ignored.

## 2. Base network files

| File | Made by | Command |
|---|---|---|
| `midtown_east.osm` | SCRUM-5 / SCRUM-30 (OSMnx) | `python -m auris.cli.bootstrap_network` |
| `base.net.xml` | SCRUM-6 / SCRUM-30 (netconvert, `config/sumo/netconvert.netccfg`) | `python -m auris.cli.bootstrap_network` (or `python -m auris.cli.build_base_network` from local `.osm`) |
| `manifest.json` | SCRUM-30 (HLD §3.4.4 manifest) | `python -m auris.cli.bootstrap_network` / `python -m auris.cli.build_base_network` |
| `*.meta.json` | the same commands | per-artifact SHA-256 checksums, source versions, topology stats |

`base.net.xml` must never change during normal use (MK2). Each scenario works
on its own copy.

## 3. Manual SUMO run (SCRUM-7)

A prototype run with **random demand**: it shows that the whole SUMO chain
works and gives the team a real `edgedata-output.xml`. The real demand model
(R2: Gravity → OD → od2trips → duarouter) replaces `randomTrips` later.

### 3.1 What runs

```
randomTrips.py ──► trips.trips.xml ──duarouter──► routes.rou.xml
                                                     │
config/sumo/edgedata.add.xml ──copy──► jobs/<id>/    │
config/sumo/sumo.sumocfg.template ──render──► jobs/<id>/sumo.sumocfg
                                                     ▼
                                              sumo (no GUI)
                                                     ▼
                       edgedata-output.xml, statistics.xml, sumo.log
```

Everything is written to one job folder, `auris-data/jobs/<uuid>/`.
SUMO resolves the relative output path in `edgedata.add.xml` against the
folder of that file. `/config` is read-only in Docker, so the script copies
the file into the job folder before the run.

### 3.2 Prerequisites

- Docker Desktop is running.
- The worker image is built (it has the team SUMO version 1.28.0, the same
  netconvert version that made `base.net.xml`):

  ```
  docker compose build auris-worker
  ```

  A local `pip install eclipse-sumo==1.28.0` also works where Windows
  allows unsigned programs (Smart App Control blocks them on some machines).

### 3.3 Command

Run from the repo root. The mounts are the same as for `auris-worker`.
`--cpus 4 --memory 8g` is the R13 reference machine (HLD: 4 cores / 8 GB).

PowerShell:

```powershell
docker run --rm --cpus 4 --memory 8g --user 1000:1000 `
  -v "${PWD}\auris-data:/data" `
  -v "${PWD}\config:/config:ro" `
  -v "${PWD}\scripts:/scripts:ro" `
  auris/worker:latest sh /scripts/manual_sumo_run.sh
```

bash (Linux / macOS / Git Bash):

```bash
docker run --rm --cpus 4 --memory 8g --user 1000:1000 \
  -v "$PWD/auris-data:/data" \
  -v "$PWD/config:/config:ro" \
  -v "$PWD/scripts:/scripts:ro" \
  auris/worker:latest sh /scripts/manual_sumo_run.sh
```

Optional settings with `-e NAME=value`:

| Variable | Default | Meaning |
|---|---|---|
| `PERIOD` | `1.2` | seconds between generated trips; 1.2 s = 3000 vehicles/hour |
| `BEGIN` / `END` | `25200` / `32400` | 07:00–09:00 as seconds since midnight (R7 peak window) |
| `SEED` | `42` | fixed seed: the same settings give the same result |
| `JOB_ID` | new UUID | name of the job folder |

The script prints the job folder, the time of each step and the trip
statistics.

### 3.4 randomTrips settings

| Option | Why |
|---|---|
| `-b 25200 -e 32400 -p 1.2` | 6000 trips spread evenly over 07:00–09:00 |
| `--fringe-factor 10` | most trips enter and leave at the edge of the area (through traffic, as in Midtown) |
| `--min-distance 300` | no trips of a few metres |
| `--validate` | drops trips without a route; about 2.7% of the random pairs (164 of 6164) touch the 4 boundary junctions that are not fully connected (one-way street ends), and randomTrips replaces them |
| `--remove-loops`, `departLane="best" departSpeed="max"` | realistic insertion, fewer artificial jams at the start |
| `-r routes.rou.xml` | randomTrips also runs duarouter (shortest routes) |

### 3.5 Output files in `jobs/<uuid>/`

| File | Content |
|---|---|
| `trips.trips.xml` | random origin/destination pairs |
| `routes.rou.xml` | routed vehicles (input to sumo) |
| `edgedata.add.xml` | copy of the edge data definition |
| `sumo.sumocfg` | rendered run configuration |
| `edgedata-output.xml` | **main result**: one row per edge per 300 s interval |
| `statistics.xml` | totals: inserted vehicles, teleports, mean trip values |
| `sumo.log`, `randomtrips.log` | logs |
| `timing.txt` | measured time of each step |

### 3.6 `edgedata-output.xml` format (input of the edgedata parser)

```xml
<interval begin="25200.00" end="25500.00" id="edgedata">
    <edge id="-375165665" sampledSeconds="64.37" traveltime="2.12" density="266.67"
          laneDensity="133.33" occupancy="10.63" waitingTime="48.00" timeLoss="59.47"
          speed="2.14" speedRelative="0.08" departed="4" arrived="1" entered="23"
          left="26" flow="90.74" .../>
```

- 24 intervals (07:00–09:00, 300 s each) × 101 edges = 2424 rows.
- A small sample (first 2 intervals) is in
  `backend/tests/fixtures/edgedata-output.sample.xml` for parser tests.
- **Edge ids** come from OSM way ids: a leading `-` is the opposite direction
  of a two-way way, `#n` is the n-th piece of a way after splitting.
  Internal (junction) edges are not written.
- **Empty edges** (no vehicle in the interval) have `sampledSeconds="0.00"`
  and **no** `speed`, `density`, `timeLoss`, `traveltime` attributes. The
  parser must treat a missing attribute as "no data" (`None`), never as 0.
- **Jammed edges** can have vehicles, `speed` and `density` but **no**
  `traveltime` (55 of 2424 rows in the full sample, for example
  `-710571390#0`). Every value is optional on its own.
- Units: `speed` m/s; `speedRelative` = speed / speed limit; `density`
  vehicles/km; `laneDensity` vehicles/km/lane; `occupancy` %; `traveltime`
  s (mean); `waitingTime`, `timeLoss` s (summed over vehicles);
  `sampledSeconds` vehicle-seconds; `flow` vehicles/hour; `entered`, `left`
  vehicle counts.
- Read this file with `auris.analysis.parsers.edgedata_parser.parse_edgedata()`.
  It returns the values per edge in interval order, converts `speed` to km/h,
  keeps internal (`:`) edges apart and raises `OutputParseError` for a missing,
  truncated or malformed file. A copy cut in the middle is in
  `backend/tests/fixtures/edgedata-output.truncated.sample.xml`.
- The header comment holds the run time, so two identical runs differ only in
  that comment. Compare files without it.

### 3.7 Measured results (29 Nov 2026)

Network: `base.net.xml` sha256 `3b49d112…` (101 edges, untagged roads at
11.18 m/s). Image `auris/worker:latest` (SUMO 1.28.0), seed 42.
Machine: Intel Core i5-1155G7 laptop, Docker Desktop (WSL 2, kernel 6.18),
container limited with `--cpus 4 --memory 8g`. The Docker VM itself has
only ~4 GB, so the memory limit was not reached; sumo used one core.

| PERIOD | Vehicles/hour | Vehicles | Teleports | Mean time loss | randomTrips + duarouter | sumo | Total |
|---|---|---|---|---|---|---|---|
| 2.0 s | 1800 | 3600 | 0 | 80 s | 2.2 s | 2.9 s | 5.2 s |
| **1.2 s** | **3000** | **6000** | **0** | **85 s** | **2.2–3.5 s** | **5.1–6.6 s** | **7.4–10.1 s** (3 runs) |
| 0.8 s | 4500 | 9001 | 0 | 94 s | 3.8 s | 8.5 s | 12.4 s |
| 0.5 s | 7200 | 14400 | 2372 (gridlock) | 918 s | 4.9 s | 100.7 s | 105.7 s |

- At 1.2 s the run takes about 10 s, far below the 180 s limit (R13).
- Run time depends on **congestion**, not only on the network size: at
  0.5 s the network locks up and sumo becomes about 12× slower (106 s).
  Gridlocked scenarios are the risk for R13.
- Compared with the first network (21 Nov, 100 km/h on untagged roads, no
  `primary_link`), the network now carries more traffic before it locks up:
  0.8 s gave 1747 teleports then and 0 now.
- Three runs with the same settings gave identical `edgedata-output.xml` and
  `routes.rou.xml` (apart from the header comment).

### 3.8 Known limitations

- Random demand is not real demand; numbers are not calibrated (R11, R12).
- Traffic lights are guessed by netconvert with default timings, not NYC
  signal plans.
- No warm-up: the network is empty at 07:00, so the first interval is lighter.

## 4. SUMO tools in code (SCRUM-24)

The rules for SUMO calls in code (wrappers, tool list, path checks, time
limits, cleanup after a timeout) are in
`.claude/skills/auris-notes/notes/backend/sumo.md`. This section only shows
the log files that a job folder contains.

### 4.1 Logs in `jobs/<uuid>/logs/`

| File | Content |
|---|---|
| `logs/<tool>.log` | stdout and stderr of the tool, written live while it runs |

- Each run starts with a header line (`=== <tool> started <time> job=<id> ===`)
  and the arguments, and ends with a result line. A second run of the same tool
  is added to the end of the same file.
- The rendered `sumo.sumocfg` no longer has a `<log>` entry, so jobs have no
  `sumo.log` in the job folder root. The manual script
  (`scripts/manual_sumo_run.sh`) still writes `sumo.log` itself.

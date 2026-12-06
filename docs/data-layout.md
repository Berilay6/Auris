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
| `base_network/` | bootstrap commands only (read-only for the worker) | `midtown_east.osm`, `base.net.xml` and their `.meta.json` files |
| `demand/` | demand preparation (AS4) | OD matrix, trips, routes for the baseline |
| `scenarios/<id>/` | backend | `scenario.json`, `modified.net.xml` |
| `jobs/<id>/` | worker | one simulation run: inputs, logs, raw SUMO output |
| `results/<id>/` | backend / analysis | `metrics.json` sent to the client |

Ids are lowercase UUIDs. Files whose names start with `.` or end with `.tmp`
are unfinished atomic writes and must be ignored.

Only `base_network/*.osm`, `base.net.xml` and their `.meta.json` files are in
Git. Everything else under `auris-data/` is ignored.

## 2. Base network files

| File | Made by | Command |
|---|---|---|
| `midtown_east.osm` | SCRUM-5 (OSMnx) | `python -m auris.cli.bootstrap_network` |
| `base.net.xml` | SCRUM-6 (netconvert, `config/sumo/netconvert.netccfg`) | `python -m auris.cli.build_base_network` |
| `*.meta.json` | the same commands | SHA-256 checksums, source versions, topology stats |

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
- Units: `speed` m/s; `speedRelative` = speed / speed limit; `density`
  vehicles/km; `laneDensity` vehicles/km/lane; `occupancy` %; `traveltime`
  s (mean); `waitingTime`, `timeLoss` s (summed over vehicles);
  `sampledSeconds` vehicle-seconds; `flow` vehicles/hour; `entered`, `left`
  vehicle counts.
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

Code never starts a SUMO tool directly. It calls the wrappers in
`auris.sumo.tools` (`netconvert`, `od2trips`, `duarouter`, `sumo`), which call
`auris.sumo.cli.run_tool()`. `run_tool()`:

- runs only these four tools, with an argument list and no shell;
- refuses argument paths outside the work folder, `base_network/` and the
  config folder (`AURIS_CONFIG_DIR`); write protection of `base_network/` and
  `/config` comes from the read-only Docker mounts;
- stops a tool after its time limit: SIGTERM, then SIGKILL after 5 s.

The wrappers add the tool's default config file from `config/sumo/` with `-c`
(`od2trips.od2tcfg`, `duarouter.duarcfg`); `config=None` turns this off. A
missing or empty config file is refused before the tool starts. `netconvert`
has no default config file: `config/sumo/netconvert.netccfg` is only for the
base network. `sumo` always needs the job's rendered `sumo.sumocfg`.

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

### 4.2 Time limits

| Tool | Default limit |
|---|---|
| `duarouter`, `sumo` | `SIMULATION_TIMEOUT_SECONDS` (`.env`, default 180 s) |
| `netconvert`, `od2trips` | 60 s (`auris/sumo/tools.py`) |

The job as a whole (duarouter + sumo) must stay within
`SIMULATION_TIMEOUT_SECONDS` (HLD TH4). The worker does this by passing the
remaining time as `timeout=`.

### 4.3 When a tool is stopped

After a timeout, files in the work folder that the tool created or changed
are deleted, so no half-written output is left. `logs/` is kept, so the
reason can still be read.

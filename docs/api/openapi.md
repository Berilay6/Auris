# REST API contract

The endpoints between the frontend and the backend (SCRUM-29, HLD §3.6). Both
sides build against this document. A running backend shows the same contract
with forms to try it at `/docs`.

Status: **draft, waiting for the team's agreement.** After that a change here
needs the agreement of the frontend and the backend.

The scenario, simulate, job and result endpoints are **stubs** today: they
check the request and answer with fixed samples, but store nothing and never
start SUMO. Paths, bodies and error codes stay the same when the real services
replace them. See [Trying the stubs](#6-trying-the-stubs).

## 1. Endpoints

| Endpoint | Success | Error codes | State |
|---|---|---|---|
| `GET /api/health` | 200 | | real |
| `GET /api/system/status` | 200 | | real |
| `GET /api/network` | 200 | `BASE_NETWORK_MISSING`, `BASE_NETWORK_CORRUPT` | real |
| `POST /api/scenarios` | 201 | `INVALID_REQUEST` | stub |
| `GET /api/scenarios` | 200 | | stub |
| `GET /api/scenarios/active` | 200 | `INVALID_REQUEST`, `NO_ACTIVE_SCENARIO` | stub |
| `POST /api/scenarios/{scenarioId}/activate` | 200 | `INVALID_REQUEST`, `SCENARIO_NOT_FOUND` | stub |
| `POST /api/scenarios/{scenarioId}/interventions` | 201 | `INVALID_REQUEST`, `INVALID_INTERVENTION`, `SCENARIO_NOT_FOUND` | stub |
| `DELETE /api/scenarios/{scenarioId}/interventions/{interventionId}` | 200 | `INVALID_REQUEST`, `SCENARIO_NOT_FOUND`, `INTERVENTION_NOT_FOUND` | stub |
| `POST /api/simulate` | 202 | `INVALID_REQUEST`, `INVALID_INTERVENTION`, `ISOLATED_NODES`, `NETCONVERT_FAILED`, `SCENARIO_NOT_FOUND`, `DEMAND_NOT_READY`, `BASE_NETWORK_MISSING`, `BASE_NETWORK_CORRUPT`, `DISK_LOW`, `QUEUE_UNAVAILABLE`, `CIRCUIT_BREAKER_OPEN` | stub |
| `GET /api/jobs/{jobId}` | 200 | `INVALID_REQUEST`, `JOB_NOT_FOUND` | stub |
| `GET /api/results/baseline` | 200 | `INVALID_REQUEST`, `BASELINE_NOT_READY` | stub |
| `GET /api/results/{jobId}` | 200 | `INVALID_REQUEST`, `JOB_NOT_FOUND`, `RESULT_NOT_READY`, `JOB_FAILED` | stub |

## 2. General rules

- Bodies are JSON with camelCase names. Every answer has a body; HTTP 204 is
  not used.
- An unknown field in a request is an error, not ignored.
- A field without a value is sent as `null`; it is not left out.
- Scenario, intervention, job and alert ids are lowercase UUIDs made by the
  server. Road and junction ids are the SUMO ids of `GET /api/network`.
- Points in time (`createdAt`, ...) are UTC: `2026-12-23T09:00:00Z`.
- A **time range** is `{"start": "07:00:00", "end": "09:00:00"}`: clock times of
  an average day, without a date or time zone. `start` must be before `end`, so
  a range cannot cross midnight. Requests may also use the short form `07:00`.
- Units: speed km/h, delay and travel time seconds, density vehicles/km.
- Texts are in English. Clients decide by `code`, never by `message`.

## 3. Scenarios

A scenario is a named list of interventions. One scenario is **active**: the
one the user is working on. The BASELINE scenario (today's network, no
interventions) belongs to the server and is not in the list.

### `POST /api/scenarios`

Creates an empty scenario and makes it the active one. `name` has 1 to 100
characters. `description` is optional and has at most 1000.

Request:

```json
{"name": "Night test", "description": "Fewer lanes at night."}
```

Answer `201`:

```json
{
  "scenarioId": "5b4c1e30-9d6f-4a4c-9b3e-2fa08c7d6e5f",
  "name": "Night test",
  "description": "Fewer lanes at night.",
  "scenarioType": "INTERVENTION",
  "createdAt": "2026-12-23T09:00:00Z",
  "interventions": []
}
```

### `GET /api/scenarios`

The user's scenarios. `activeScenarioId` is `null` when none is active. With no
scenario yet, the list is empty; that is not an error.

Answer `200`:

```json
{
  "activeScenarioId": "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d",
  "scenarios": [
    {
      "scenarioId": "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d",
      "name": "Lane closure test",
      "description": "One lane closed on East 57th Street.",
      "scenarioType": "INTERVENTION",
      "createdAt": "2026-12-23T09:00:00Z",
      "interventions": [
        {
          "interventionId": "1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
          "interventionType": "LANE_CLOSURE_OR_ADDITION",
          "targetElementId": "-388696206#2",
          "params": {"laneCount": 1}
        },
        {
          "interventionId": "2b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e",
          "interventionType": "JUNCTION_CONVERSION",
          "targetElementId": "42432847",
          "params": {"junctionType": "ROUNDABOUT"}
        }
      ]
    },
    {
      "scenarioId": "4a3b0d2f-8c5e-4f3b-8a2d-1e9f7b6c5d4e",
      "name": "One-way test",
      "description": "",
      "scenarioType": "INTERVENTION",
      "createdAt": "2026-12-23T09:00:00Z",
      "interventions": []
    }
  ]
}
```

### `GET /api/scenarios/active`

The active scenario, in the form of one item of the list above. Before the
first scenario is created the answer is 404 `NO_ACTIVE_SCENARIO`.

### `POST /api/scenarios/{scenarioId}/activate`

Makes another scenario the active one and answers with it. No request body.

### `POST /api/scenarios/{scenarioId}/interventions`

Adds one intervention and answers `201` with the **whole scenario**; the new
intervention is the last item. The server creates `interventionId`.

Request:

```json
{
  "interventionType": "LANE_CLOSURE_OR_ADDITION",
  "targetElementId": "-388696206#2",
  "params": {"laneCount": 1}
}
```

| `interventionType` | Target | `params` |
|---|---|---|
| `LANE_CLOSURE_OR_ADDITION` | road | `laneCount`: the new number of lanes, 1 to 6; 0 closes the road |
| `ONE_WAY_CONVERSION` | road | none (`{}`); the target keeps its direction, the opposite road is removed |
| `ROAD_TYPE_AND_SPEED_CHANGE` | road | `speedLimit` (10 to 120 km/h), `roadType` (`highway.primary`, `highway.secondary`, `highway.residential`), or both |
| `JUNCTION_CONVERSION` | junction | `junctionType`: `TRAFFIC_LIGHT`, `PRIORITY` or `ROUNDABOUT` |
| `SLIP_LANE_ADDITION` | junction | `fromEdgeId`, `toEdgeId`: the turn that gets its own lane |
| `BYPASS_ADDITION` | junction | `toNodeId`, `laneCount` (1 to 6), `speedLimit` (10 to 120 km/h) |

The limits come from `config/interventions.yaml`. A value outside them is
`INVALID_REQUEST`. `INVALID_INTERVENTION` means that the values are fine but do
not fit the network, for example the road does not exist.

### `DELETE /api/scenarios/{scenarioId}/interventions/{interventionId}`

Removes one intervention and answers `200` with the whole scenario.

## 4. Simulation

1. `POST /api/simulate` checks the scenario and puts a job in the queue.
2. The client asks `GET /api/jobs/{jobId}` until `status` is `COMPLETED` or
   `FAILED`.
3. After `COMPLETED` it reads `GET /api/results/{jobId}`.

### `POST /api/simulate`

`timeRange` is optional; the default is the morning peak, 07:00 to 09:00.

Request:

```json
{
  "scenarioId": "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d",
  "timeRange": {"start": "07:00", "end": "09:00"}
}
```

Answer `202`:

```json
{
  "jobId": "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b",
  "status": "PENDING",
  "activeJobId": null,
  "baselineRun": false
}
```

- `activeJobId`: the job that was already waiting or running, or `null`. The new
  job waits behind it.
- `baselineRun`: `true` when the scenario has no interventions. The run then
  repeats the baseline, which is allowed.

With any error answer, no job is created.

### `GET /api/jobs/{jobId}`

Answer `200`:

```json
{
  "jobId": "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b",
  "scenarioId": "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d",
  "status": "COMPLETED",
  "createdAt": "2026-12-23T09:00:00Z",
  "startedAt": "2026-12-23T09:00:02Z",
  "finishedAt": "2026-12-23T09:01:35Z",
  "error": null
}
```

| `status` | Meaning | `startedAt` | `finishedAt` | `error` |
|---|---|---|---|---|
| `PENDING` | waits in the queue | `null` | `null` | `null` |
| `RUNNING` | SUMO is running | set | `null` | `null` |
| `COMPLETED` | the result can be read | set | set | `null` |
| `FAILED` | there is no result | set | set | set |

A failed simulation is not an HTTP error. The answer is `200` and `error` holds
`{"code", "message"}`:

| Job error code | Meaning |
|---|---|
| `SIMULATION_TIMEOUT` | The run took longer than `SIMULATION_TIMEOUT_SECONDS`. |
| `SUMO_FAILED` | A SUMO tool stopped with an error. |
| `OUTPUT_PARSE_FAILED` | The SUMO output was missing or broken. |
| `WORKER_INTERRUPTED` | The worker stopped during the run. |

### `GET /api/results/{jobId}`

Answer `200` (maps shortened):

```json
{
  "jobId": "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b",
  "generatedAt": "2026-12-23T09:01:35Z",
  "timeRange": {"start": "07:00:00", "end": "09:00:00"},
  "totalTravelTime": 1350000.0,
  "averageDelay": 46.0,
  "densityMap": {"588157336#0": 48.0, "375165664#0": null},
  "speedMap": {"588157336#0": 12.5, "375165664#0": null},
  "volumeMap": {"588157336#0": 1200.0, "375165664#0": 0.0},
  "nodeDelayMap": {"42432847": 54.0, "42432856": 33.0},
  "queueLengthMap": {"42432847": 7.5, "42432856": 3.0},
  "comparison": {
    "baselineJobId": "6f7a8b9c-0d1e-4f2a-9b3c-4d5e6f7a8b9c",
    "totalTravelTimeChangePct": 12.5,
    "averageDelayChangePct": 15.0
  },
  "alerts": [
    {
      "alertId": "7a8b9c0d-1e2f-4a3b-8c4d-5e6f7a8b9c0d",
      "targetNodeId": "42432847",
      "delayRatio": 1.8,
      "severity": "WARNING"
    }
  ],
  "warnings": [
    {"code": "UNROUTED_DEMAND", "message": "12 vehicles had no route and were left out."}
  ]
}
```

| Field | Meaning | Key | Unit |
|---|---|---|---|
| `totalTravelTime` | travel time of all vehicles together | | s |
| `averageDelay` | mean delay per vehicle | | s |
| `densityMap` | traffic density | road | vehicles/km |
| `speedMap` | mean speed | road | km/h |
| `volumeMap` | vehicles in the whole time range | road | vehicles |
| `nodeDelayMap` | mean delay | junction | s |
| `queueLengthMap` | mean queue length | junction | vehicles |
| `comparison` | change against the baseline; negative means less | | % |
| `alerts` | junctions that got worse; `delayRatio` is the new delay divided by the baseline delay, `severity` is `WARNING` or `CRITICAL` | | |
| `warnings` | limits of the whole run. Show `message`, also for an unknown `code` | | |

Missing data is never sent as 0:

- `null` inside a map: that road or junction had no data, for example no
  vehicle used the road.
- `null` instead of a map: the metric was not calculated. `densityMap` is always
  a map.
- `comparison` is `null` when there is no baseline result for the same time
  range. A percentage in it is `null` when it cannot be given, for example
  because the baseline value is 0.

A result stays available after its job record was cleaned up. Then
`GET /api/jobs/{jobId}` answers 404 while the result still answers 200.

### `GET /api/results/baseline`

The result of today's network without interventions, in the same form.
`comparison` is `null`. The query parameters `start` and `end` choose the time
range, for example `/api/results/baseline?start=11:00&end=13:00`. The default is
07:00 to 09:00.

Results are only compared with the baseline of the **same** time range, so
each range needs its own baseline run. The preparation of a time range produces
it. If it is missing, the answer is 404 `BASELINE_NOT_READY`, and the user can
run an empty scenario for that range.

## 5. Errors

Every error has the same flat body:

```json
{
  "code": "SCENARIO_NOT_FOUND",
  "message": "The scenario does not exist.",
  "suggestion": "Select another scenario or create a new one."
}
```

HTTP 400 bodies also have `failedCheck` and `isolatedNodes`. The second one lists
the junctions that were cut off, so that the map can show them; it is empty for
the other codes:

```json
{
  "code": "ISOLATED_NODES",
  "message": "The interventions cut off part of the network.",
  "suggestion": "Undo the intervention.",
  "failedCheck": "CONNECTIVITY",
  "isolatedNodes": ["42432847", "42432856"]
}
```

The HTTP status says who can solve the problem:

- **400**: the request is wrong; the user changes it. HTTP 422 is not used.
- **404**: the thing does not exist; `code` says which one.
- **409**: the request is fine, but the current state does not allow it.
- **503**: the server is not ready.

### Error catalogue

`message` can be more exact than the text here. For `INVALID_REQUEST` it names
the field, for example `params: laneCount must be between 1 and 6, got 99`.

| Status | `code` | `failedCheck` | Default `message` | `suggestion` |
|---|---|---|---|---|
| 400 | `INVALID_REQUEST` | `REQUEST_SCHEMA` | The request is not valid. | Correct the request and send it again. |
| 400 | `INVALID_INTERVENTION` | `INTERVENTION` | The intervention cannot be applied to the selected road or junction. | Change or undo the intervention. |
| 400 | `ISOLATED_NODES` | `CONNECTIVITY` | The interventions cut off part of the network. | Undo the intervention. |
| 400 | `NETCONVERT_FAILED` | `NETCONVERT` | The road network could not be rebuilt with these interventions. | Undo the intervention. |
| 404 | `SCENARIO_NOT_FOUND` | | The scenario does not exist. | Select another scenario or create a new one. |
| 404 | `INTERVENTION_NOT_FOUND` | | The scenario has no such intervention. | Reload the scenario. |
| 404 | `JOB_NOT_FOUND` | | The simulation job does not exist. | Start a new simulation. |
| 404 | `NO_ACTIVE_SCENARIO` | | There is no active scenario yet. | Create a scenario. |
| 404 | `BASELINE_NOT_READY` | | There is no baseline result for this time range. | Run an empty scenario for this time range. |
| 409 | `DEMAND_NOT_READY` | | Traffic demand is not prepared for this time range. | Select another time range or prepare the demand for this one. |
| 409 | `RESULT_NOT_READY` | | The simulation has not finished yet. | Wait until the job is COMPLETED. |
| 409 | `JOB_FAILED` | | The simulation failed, so it has no result. | Read the error of the job and start the simulation again. |
| 503 | `BASE_NETWORK_MISSING` | | Base network files are missing; map cannot be loaded. | Run `python -m auris.cli.bootstrap_network` to initialize auris-data/base_network/. |
| 503 | `BASE_NETWORK_CORRUPT` | | Base network integrity check failed against manifest.json. | Regenerate the base network with `python -m auris.cli.build_base_network --force`. |
| 503 | `DISK_LOW` | | Free disk space is too low to start a simulation. | Free some disk space and try again. |
| 503 | `QUEUE_UNAVAILABLE` | | The simulation queue cannot be reached. | Check that the broker and worker containers are running, then try again. |
| 503 | `CIRCUIT_BREAKER_OPEN` | | Simulations are paused after repeated failures. | Check the worker logs before starting new simulations. |

## 6. Trying the stubs

Temporary: this section goes away with the stubs.

A stub stores nothing. A created scenario is not in the next list, and a started
job is already `COMPLETED` when it is read. To try an error, send a special id.
All of them start with `00000000-0000-4000-8000-000000`; the table gives the
last six digits, which begin with the HTTP status.

| Last digits | Used as | Effect |
|---|---|---|
| `400001` | `scenarioId` in `POST /api/simulate` | `ISOLATED_NODES` |
| `400002` | the same | `NETCONVERT_FAILED` |
| `400003` | the same, or when adding an intervention | `INVALID_INTERVENTION` |
| `404001` | any `scenarioId` | `SCENARIO_NOT_FOUND` |
| `409001` | `scenarioId` in `POST /api/simulate` | `DEMAND_NOT_READY` |
| `503001` | the same | `BASE_NETWORK_MISSING` |
| `503002` | the same | `BASE_NETWORK_CORRUPT` |
| `503003` | the same | `DISK_LOW` |
| `503004` | the same | `QUEUE_UNAVAILABLE` |
| `503005` | the same | `CIRCUIT_BREAKER_OPEN` |
| `404002` | `interventionId` | `INTERVENTION_NOT_FOUND` |
| `404003` | `jobId` | `JOB_NOT_FOUND` |
| `409002` | `jobId` | a `RUNNING` job; its result is `RESULT_NOT_READY` |
| `409003` | `jobId` | a `PENDING` job; its result is `RESULT_NOT_READY` |
| `409004` | `jobId` | a `FAILED` job; its result is `JOB_FAILED` |

Two endpoints have no id, so they take a query parameter instead:

- `/api/scenarios/active?sample=NO_ACTIVE_SCENARIO`
- `/api/results/baseline?sample=BASELINE_NOT_READY`

`INVALID_REQUEST` needs no special id: send a wrong request. Any other valid id
gives the success answer. `POST /api/simulate` with the scenario
`4a3b0d2f-8c5e-4f3b-8a2d-1e9f7b6c5d4e` answers with `baselineRun: true` and an
`activeJobId`.

# frontend/src/api

Code: `frontend/src/api/`, `frontend/src/constants/errorCodes.js`,
`frontend/src/constants/timeWindows.js`, `backend/auris/api/`,
`backend/auris/orchestration/system_status.py` ·
Related: every backend route the frontend calls

The browser talks only to the frontend origin. Vite (in development) and
Nginx (in Docker) forward every path that starts with `/api` to the FastAPI
backend. The `/api` prefix is not removed on the way.

## Rules

- Send every backend request through `get`, `post` or `del` in
  `frontend/src/api/client.js`. Never call `fetch` directly in components or hooks.
- Pass paths without the `/api` prefix, for example `get('/health')`. The client
  adds the prefix. Never write a host name such as `http://localhost:8000`.
- A failed request throws `ApiError`. Its `status` is the HTTP status code, or
  `null` when no response arrived. `body` is the unchanged JSON error body, or
  `null` when the response was not a JSON object (for example an Nginx 502 page).
  `code` is `body.code` or `null`. Read details such as `isolatedNodes` from
  `error.body`. The client never retries a request (HLD §3.6.3).
- Compare `error.code` with `ERROR_CODES`, and the `error.code` of a FAILED job
  with `JOB_ERROR_CODES`, from `frontend/src/constants/errorCodes.js`. Never
  write a code as a string in a component. When a code is added to
  `docs/api/openapi.md`, add it to `errorCodes.js` in the same commit;
  `errorCodes.test.js` compares both.
- Send a time range as `{start, end}` (the `timeRange` of an entry in
  `frontend/src/constants/timeWindows.js`), never the entry's `id`. `start` must
  be before `end`, so a range cannot reach midnight.
- The client reads responses with `response.json()`. An empty body (for example
  HTTP 204) is not supported yet. Change the client before you add such an endpoint.
- Backend: every route must be under `/api`. The health route is `GET /api/health`
  and returns HTTP 200 with a JSON body (for example `{"status": "ok"}`) when the
  API is up. The Docker healthcheck of `auris-backend` uses it. The frontend does
  not call it; API reachability comes from `/api/system/status`.
- Backend dependencies use `Annotated[..., Depends(...)]` aliases in
  `auris/api/deps.py` (for example `DataLayoutDep`), never `= Depends(...)` in
  argument defaults (`ruff` rule `B008`).
- Cold-start readiness is `GET /api/system/status` → HTTP 200 with
  `{baseNetwork: "ok"|"missing"|"corrupt", demand: {"07:00-09:00": "ok"|"missing", ...}, queue: "ok"|"down", breakerOpen: bool, diskLow: bool}`.
  Startup (`lifespan`) logs warnings when artifacts are missing or corrupt and
  never crashes the API process, so the UI can show the setup state.
- `GET /api/network` verifies `base.net.xml` against `manifest.json`
  (`base_network.sha256`) and serves `{edges: FeatureCollection, nodes: FeatureCollection}`
  from an in-memory cache keyed by `(resolved_path, sha256)`. When the base
  network is missing or corrupt, it returns HTTP 503 with a flat
  `{code, message, suggestion}` JSON body (`BASE_NETWORK_MISSING` or
  `BASE_NETWORK_CORRUPT`).
- Cold-start gate: `App.jsx` reads `GET /api/system/status` once (hook
  `useSystemStatus`) and renders `MapDashboardScreen` only when `baseNetwork`
  is `"ok"`. Any other value, including an unknown one, shows
  `SetupRequiredScreen`. An `ApiError` (no response or any non-2xx status) shows
  the "backend unreachable" screen. Never mount the map or load its data files
  before this check passes; new screens go behind the same gate.
- Read `/api/system/status` only at startup and when the user presses "retry".
  Never poll it: every call hashes `base.net.xml`.
- Components never request the system status themselves. `App` passes the
  response body down as the `systemStatus` prop.
- A failed `GET /api/network` is shown on the map with `describeNetworkError`
  (`utils/networkLoadError.js`): no response, or a non-JSON body (Nginx
  502/504 while the backend is down), means "backend unreachable";
  `BASE_NETWORK_MISSING` / `BASE_NETWORK_CORRUPT` reuse the texts and commands
  of `BASE_NETWORK_PROBLEMS` in `constants/systemStatus.js`. Retrying loads
  only `/api/network` again, never `/api/system/status`.
- Setup commands shown in the UI must match the `suggestion` of the
  `/api/network` 503 errors: `BASE_NETWORK_MISSING` →
  `python -m auris.cli.bootstrap_network` (downloads OSM, needs internet);
  `BASE_NETWORK_CORRUPT` → `python -m auris.cli.build_base_network --force`
  (rebuilds offline from the local `midtown_east.osm` and keeps the edge ids).
  Change the backend and `frontend/src/constants/systemStatus.js` in the same commit.
- `docs/api/openapi.md` is the API contract. Read it before you write a route
  or call one. Change a path, body, status or error code only after the team
  agrees, and update the document, the route and
  `backend/tests/unit/api/test_openapi_contract.py` in the same commit.
- Backend routes send errors only with `raise ApiError(code)` from
  `auris/api/error_handlers.py`, and list their codes with
  `responses=error_responses(...)`. Status and texts live in `ERROR_CATALOG`
  (`auris/api/schemas/errors.py`); add a new code there first. Exception:
  `routes/network.py` repeats the texts of its two codes; change both places.
- Status codes: 400 the request is wrong (never FastAPI's 422), 404 the thing
  does not exist (each with its own `code`, never 200 with `null`), 409 the
  state does not allow it, 503 the server is not ready. A FAILED job is not an
  HTTP error: `GET /api/jobs/{jobId}` answers 200 with `error` set.
- API texts are English. The UI decides by `code`, never by `message`.
- The scenario, simulate, job and result routes are stubs. Their data, the
  special error ids and `?sample=` come from `auris/api/samples.py` and are
  temporary. When a real service replaces a stub, keep the contract and remove
  its samples.

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-11-22 | SCRUM-20 | All frontend API calls go through `client.js` with `/api` paths | Kaan |
| 2026-11-22 | SCRUM-20 | Health route is `GET /api/health`; any 2xx means "API up" | Kaan |
| 2026-11-22 | SCRUM-20 | Correction: the health response must also be valid JSON (the client calls `response.json()`) | Kaan |
| 2026-12-14 | SCRUM-31 | Added `GET /api/system/status` cold-start readiness check; missing/corrupt data logs a warning instead of crashing startup | Yankı |
| 2026-12-14 | SCRUM-31 | Added `GET /api/network` (`{edges, nodes}` cached in memory by `(path, sha256)`) and HTTP 503 `BASE_NETWORK_MISSING` / `BASE_NETWORK_CORRUPT` flat `{code, message, suggestion}` errors | Yankı |
| 2026-12-14 | SCRUM-31 | FastAPI routes use `Annotated[..., Depends(...)]` (`DataLayoutDep` in `auris/api/deps.py`) for `ruff` `B008` | Yankı |
| 2026-12-22 | SCRUM-37 | Cold-start gate in `App.jsx`: map renders only when `baseNetwork` is `ok`; other or unknown values show the setup screen; `ApiError` shows "backend unreachable" | Beril |
| 2026-12-22 | SCRUM-37 | `/api/system/status` is read at startup and on retry only, never polled | Beril |
| 2026-12-22 | SCRUM-37 | System status has one reader (`App`); components get it as the `systemStatus` prop | Beril |
| 2026-12-22 | SCRUM-37 | UI setup commands match the `/api/network` 503 `suggestion`: missing → `bootstrap_network`, corrupt → offline `build_base_network --force` | Beril |
| 2026-12-22 | SCRUM-37 | Correction: the status badge no longer calls `/api/health`; it shows the `/api/system/status` body. `/api/health` stays for the Docker healthcheck | Beril |
| 2026-12-23 | SCRUM-29 | `docs/api/openapi.md` is the API contract, guarded by `test_openapi_contract.py`; changes need the team's agreement | Kaan |
| 2026-12-23 | SCRUM-29 | One error catalogue (`ERROR_CATALOG`), raised with `ApiError(code)` | Kaan |
| 2026-12-23 | SCRUM-29 | Wrong requests are 400 `INVALID_REQUEST`, not 422; missing things are always 404 with their own `code`; a FAILED job answers 200 | Kaan |
| 2026-12-23 | SCRUM-29 | API texts are English; clients decide by `code` | Kaan |
| 2026-12-23 | SCRUM-29 | Stub routes with fixed samples, special error ids and `?sample=`, all temporary | Kaan |
| 2026-12-24 | SCRUM-27 | `client.js` also has `del`; `ApiError` carries `code` and the unchanged `body`; no retries in the client | Kaan |
| 2026-12-24 | SCRUM-27 | Error codes are constants in `errorCodes.js`, compared with `openapi.md` by a test | Kaan |
| 2026-12-24 | SCRUM-27 | The UI sends `{start, end}`, not the option id; Night is 21:00–23:00 instead of 22:00–00:00 | Kaan |
| 2026-12-26 | SCRUM-33 | Network load errors are mapped by `code`/`status` in `describeNetworkError`; non-JSON 502/504 counts as unreachable; 503 texts come from `systemStatus.js` | Yankı |

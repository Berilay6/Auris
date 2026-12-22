# frontend/src/api

Code: `frontend/src/api/`, `backend/auris/api/`, `backend/auris/orchestration/system_status.py` ·
Related: every backend route the frontend calls

The browser talks only to the frontend origin. Vite (in development) and
Nginx (in Docker) forward every path that starts with `/api` to the FastAPI
backend. The `/api` prefix is not removed on the way.

## Rules

- Send every backend request through `get` or `post` in
  `frontend/src/api/client.js`. Never call `fetch` directly in components or hooks.
- Pass paths without the `/api` prefix, for example `get('/health')`. The client
  adds the prefix. Never write a host name such as `http://localhost:8000`.
- A failed request throws `ApiError`. Its `status` is the HTTP status code, or
  `null` when no response arrived.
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
- Setup commands shown in the UI must match the `suggestion` of the
  `/api/network` 503 errors: `BASE_NETWORK_MISSING` →
  `python -m auris.cli.bootstrap_network` (downloads OSM, needs internet);
  `BASE_NETWORK_CORRUPT` → `python -m auris.cli.build_base_network --force`
  (rebuilds offline from the local `midtown_east.osm` and keeps the edge ids).
  Change the backend and `frontend/src/constants/systemStatus.js` in the same commit.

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

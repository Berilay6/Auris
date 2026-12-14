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
  API is up. The status badge does not read the fields of the body, but the body
  must be valid JSON, because the client calls `response.json()`.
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

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-11-22 | SCRUM-20 | All frontend API calls go through `client.js` with `/api` paths | Kaan |
| 2026-11-22 | SCRUM-20 | Health route is `GET /api/health`; any 2xx means "API up" | Kaan |
| 2026-11-22 | SCRUM-20 | Correction: the health response must also be valid JSON (the client calls `response.json()`) | Kaan |
| 2026-12-14 | SCRUM-31 | Added `GET /api/system/status` cold-start readiness check; missing/corrupt data logs a warning instead of crashing startup | Yankı |
| 2026-12-14 | SCRUM-31 | Added `GET /api/network` (`{edges, nodes}` cached in memory by `(path, sha256)`) and HTTP 503 `BASE_NETWORK_MISSING` / `BASE_NETWORK_CORRUPT` flat `{code, message, suggestion}` errors | Yankı |
| 2026-12-14 | SCRUM-31 | FastAPI routes use `Annotated[..., Depends(...)]` (`DataLayoutDep` in `auris/api/deps.py`) for `ruff` `B008` | Yankı |

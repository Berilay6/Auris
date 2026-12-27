# Docker Compose services, startup and bootstrap

Code: `docker-compose.yml` (all services except `auris-tests`, see
`backend/tests.md`, and `auris-frontend-tests`, see `frontend/tests.md`),
`.env.example`, `scripts/bootstrap.sh`,
`scripts/bootstrap.ps1`, `frontend/Dockerfile`, and any frontend code that
loads a data file · Architecture decision: HLD §3.3, §3.7.1 (cold start),
R16 (Docker portability)

## Rules

- Services start in the order of HLD §3.7.1: `auris-broker` → `auris-backend`
  → `auris-worker` → `auris-frontend`. The presentation layer starts last.
  Keep this order with `depends_on` and `condition: service_healthy`;
  `auris-frontend` depends on both `auris-backend` and `auris-worker`. Never
  remove a `depends_on` entry or a healthcheck that this order relies on.
- `scripts/bootstrap.sh` and `scripts/bootstrap.ps1` do the same steps; change
  both in the same commit. They create `.env` from `.env.example` only when
  `.env` is missing and never overwrite an existing `.env`. They start the
  stack with `docker compose up -d --build --wait` and exit with a non-zero
  code when a build fails or a service does not become healthy.
- An image sees only its own build context folder. The frontend image is built
  from `frontend/`, so frontend code never imports a file outside `frontend/`
  (for example `../../../auris-data/...`). Static data goes in
  `frontend/public/` and is loaded with `fetch`; data that the backend owns
  comes from `/api`. Check a frontend change with
  `docker compose build auris-frontend`, not only with `npm run build`.
- `auris-backend` and `auris-worker` copy `backend/auris/` into the image at
  build time (`COPY auris ./auris`). After a code change, run
  `docker compose build auris-backend` (or `auris-worker`) before
  `docker compose run ... auris-backend python -m auris.cli.<command>`;
  otherwise the old code runs (for example "No module named
  auris.cli.<new command>"). `auris-tests` mounts `backend/` and needs no
  rebuild for code changes.

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-11-30 | SCRUM-15 | Startup order from HLD §3.7.1; `auris-frontend` also waits for a healthy `auris-worker` | Kaan |
| 2026-11-30 | SCRUM-15 | Bootstrap scripts (`.sh` + `.ps1`) never overwrite `.env` and wait for healthy services with `up --wait` | Kaan |
| 2026-11-30 | SCRUM-15 / SCRUM-17 | Frontend code never imports files outside `frontend/`; the Docker build cannot see them | Kaan |
| 2026-12-27 | SCRUM-34 | Backend and worker images hold a copy of the code: rebuild them after a code change before running a command in them | Beril |

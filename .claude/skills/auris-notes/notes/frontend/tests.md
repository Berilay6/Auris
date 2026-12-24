# Frontend tests

Code: `frontend/tests/`, the `test` script in `frontend/package.json`, the
`auris-frontend-tests` service in `docker-compose.yml`

## Rules

- Run tests only in Docker: `docker compose run --rm auris-frontend-tests [file]`.
  Never ask a teammate to install Node on their computer.
- Write tests with the runner built into Node (`node:test`, `node:assert`). It
  needs no npm package. Tests of React components are not set up yet.
- Put tests in `frontend/tests/<folder>/<file>.test.js`, mirroring `frontend/src/`.
- Tests are offline. Replace `fetch` with `mockFetch` from
  `frontend/tests/helpers/mockFetch.js`.

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-12-24 | SCRUM-27 | Frontend tests use `node:test` in Docker via the `auris-frontend-tests` service (profile `test`, read-only mount, no network) | Kaan |

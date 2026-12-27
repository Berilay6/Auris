---
name: auris-notes
description: Team rules for the Auris codebase, organised like the code tree. Use before writing, changing or reviewing code in this repo (backend, frontend, deploy, data files, AURIS_DATA_DIR, jobs, scenarios, results, ids), and whenever a task leads to a decision that teammates must know.
---

# Auris team notes

Team decisions are stored in `notes/` next to this file, one file per code
folder. The notes are written for AI assistants. Developers share their own
notes outside the repo.

## Before you write code

Find the note for the code you are working on, read its "Rules" section and
follow it. Code that uses another module must also follow that module's note.
For example, API code that writes job files must follow the storage note.

| Code path | Note |
|---|---|
| `backend/auris/storage/` and any file under the data root | `notes/backend/storage.md` |
| `backend/auris/core/` | `notes/backend/core.md` |
| `backend/auris/analysis/` and any code that reads a SUMO output file (`edgedata-output.xml`, `fcd-output.xml`) | `notes/backend/analysis.md` |
| `backend/auris/demand/`, `backend/auris/cli/prepare_demand.py`, `backend/auris/cli/build_volume_profile.py`, `scripts/plot_volume_profile.py`, and any code that reads `demand/counts_clean.csv` or `demand/volume_profile.json` | `notes/backend/demand.md` |
| `backend/auris/domain/`, `config/interventions.yaml`, and any code that reads or writes `scenario.json`, `job.json` or `metrics.json` | `notes/backend/domain.md` |
| `backend/auris/network/`, `backend/auris/cli/bootstrap_network.py`, `backend/auris/cli/build_base_network.py`, `config/sumo/netconvert.netccfg`, `config/sumo/osm-speeds.typ.xml`, `config/pilot_region.yaml`, `auris-data/base_network/` | `notes/backend/network.md` |
| `backend/Dockerfile.*`, `backend/requirements/`, `backend/auris/sumo/`, `config/sumo/`, `scripts/manual_sumo_run.sh` | `notes/backend/sumo.md` |
| `backend/tests/`, `backend/pyproject.toml` (pytest settings), the `auris-tests` service in `docker-compose.yml` | `notes/backend/tests.md` |
| `docker-compose.yml` (all other services), `.env.example`, `scripts/bootstrap.sh`, `scripts/bootstrap.ps1`, `frontend/Dockerfile`, frontend code that loads a data file | `notes/compose.md` |
| `frontend/src/api/`, `frontend/src/constants/errorCodes.js`, `frontend/src/constants/timeWindows.js`, `backend/auris/api/`, `backend/auris/orchestration/system_status.py`, and any backend route the frontend calls | `notes/frontend/api.md` |
| `frontend/tests/`, the `test` script in `frontend/package.json`, the `auris-frontend-tests` service in `docker-compose.yml` | `notes/frontend/tests.md` |
| `frontend/src/styles/` | `notes/frontend/styles.md` |
| `frontend/src/components/map/`, `frontend/src/constants/mapConfig.js` | `notes/frontend/map.md` |

If no note exists for a path, no rules have been recorded for it yet.

## Notes and docs

Coding rules live in `notes/`. Files in `docs/` describe how things work and
what the system offers (data formats, manual commands, the API contract).
When a doc and a note disagree, ask the user which one is right.

| Need | Read |
|---|---|
| Data folder layout, manual SUMO run, `edgedata-output.xml` format, measured run times | `docs/data-layout.md` |
| REST endpoints, request and response examples, error codes (SCRUM-29) | `docs/api/openapi.md` |

## When a task leads to a decision

If the user makes a decision that teammates must know, suggest that they run
`/note` to record it. Do not edit the notes without that command.

## Note format

Each note has two sections:

- **Rules:** short, precise rules in English. Say what to do and what never to do.
- **Decision log:** a table with the columns Date, Task, Decision, Who.
  Rows are never deleted. A removed rule gets a new row that starts with "Removed:".
  Rows are never edited or deleted, even if they are not committed yet. To fix a
  row, add a new row that starts with "Correction:".
  When decisions are moved into a note from another file, add them with their
  original date and author, then add one row that starts with "Moved:" and
  says where they came from. Its "Who" is the person who moved them.

## Note size

A note is read in full before every task in its area, so it should stay
short and on one topic. Do not force a split: a split must follow real topics.
Only the "Rules" section counts, not the decision log.

- **Soft limit:** more than 18 rules or more than 75 lines. Check if the note
  splits cleanly:
  1. each part is a real sub-topic with a clear name that says what it covers
     (for example `sumo-install.md`, `sumo-runs.md`); never numbered parts
     such as `install-1.md` and `install-2.md`,
  2. each part has its own code paths in the table above,
  3. no rule has to be copied into two parts,
  4. each part keeps at least 3 rules.
  If it splits cleanly, tell the user in 2–3 lines which topics the parts
  would be. Do not draft the split. If it does not split cleanly, say nothing
  and wait for the hard limit.
- **Hard limit:** more than 30 rules or more than 120 lines. Recommend a split
  and suggest running `/note`, which drafts it. The parts must still be real
  sub-topics (rule 1 above).
- How to split: move rules and their log rows word for word to the new notes.
  Log rows keep their original date and author. Each new note gets one
  "Moved:" row that names the old note. Delete the old note when all its rules
  have moved, and update the code-path table. Never split without approval.

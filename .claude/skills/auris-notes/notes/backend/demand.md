# Demand data (AS4)

Code: `backend/auris/demand/`, `backend/auris/cli/prepare_demand.py`,
`backend/auris/cli/build_volume_profile.py`, `scripts/plot_volume_profile.py`,
and any code that reads `demand/counts_clean.csv` or `demand/volume_profile.json`
· Architecture decision: HLD AS4 (§3.2.1, §3.2.4), TH6 (auditability), R2, R7, R11

## Rules

- `demand/volume_profile.json` is made from `demand/counts_clean.csv` with
  `python -m auris.cli.build_volume_profile`, after
  `python -m auris.cli.prepare_demand`. Read it only with
  `auris.demand.volume_profile.load_volume_profile()`. Take file names from
  `PROFILE_FILENAME`, `CLEAN_FILENAME` and `META_FILENAME`; never type them.
- The hourly volume of an edge is the sum of its 4 fifteen-minute slot means.
  A slot mean is the mean of all measurements of the edge in that slot (all
  days, all count points). Count points on one edge are averaged, never
  added: they count the same vehicles.
- A slot without any measurement gets the mean of the other slots of that
  hour, and the hour is flagged `estimated: true`. An hour without any
  measurement is `null`, never 0: "not measured" must not look like
  "no vehicles".
- Day types are `all`, `weekday` (Monday to Friday) and `weekend` (Saturday,
  Sunday). Public holidays are not separated.
- `volume_profile.json` (`schemaVersion` 1) holds `edges.<edgeId>.points` and
  `edges.<edgeId>.profiles.<dayType>` with 24-element `volume` (vehicles per
  hour), `sampleDays` and `estimated` arrays; hour h is h:00 to h:59 local
  NYC time. `meta` names `counts_clean.csv` and its SHA-256, the raw-data and
  `base.net.xml` SHA-256 from `counts_clean.meta.json`, the method and
  `peakSummary`. A format change raises `schemaVersion`.
- `volume_for_range(edge, start, end)` sums the hours `start` to `end - 1`
  (7, 9 = 07:00 to 09:00) and returns `None` when the edge or one of the hours
  has no counts. Estimated hours count by default; `allow_estimated=False`
  returns `None` for a range with an estimated hour. Callers handle `None`
  and never turn it into 0.
- `peakSummary` keeps edges with estimated hours and marks every entry with
  `estimated` and `minSampleDays`. Never drop or hide a weak value silently.
- matplotlib is not a project dependency; product charts are drawn in the
  frontend (HLD MK6). Check plots of demand data are scripts in `scripts/`,
  run in a throwaway container with a pinned version
  (`python:3.11-slim-bookworm`, `pip install matplotlib==3.11.2`), and write
  their PNG outside `auris-data/`. Never add matplotlib to
  `backend/requirements/`.

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-12-27 | SCRUM-34 | `volume_profile.json` is built by `build_volume_profile` after `prepare_demand` and read with `load_volume_profile()` | Beril |
| 2026-12-27 | SCRUM-34 | Hourly volume = sum of the 4 slot means over all days and count points; points on one edge are averaged, not added | Beril |
| 2026-12-27 | SCRUM-34 | An empty slot gets the mean of the other slots of its hour (`estimated: true`); an hour without data is `null`, never 0 | Beril |
| 2026-12-27 | SCRUM-34 | Weekend = Saturday and Sunday; public holidays are not separated | Beril |
| 2026-12-27 | SCRUM-34 | `volume_profile.json` schema version 1: per edge `points` and `all`/`weekday`/`weekend` profiles with `volume`, `sampleDays`, `estimated`; source SHA-256 in `meta` | Beril |
| 2026-12-27 | SCRUM-34 | `volume_for_range` is half-open, returns `None` without counts, counts estimated hours unless `allow_estimated=False` | Beril |
| 2026-12-27 | SCRUM-34 | `peakSummary` keeps estimated edges and marks them with `estimated` and `minSampleDays` | Beril |
| 2026-12-27 | SCRUM-34 | matplotlib only in throwaway containers for check plots (3.11.2); never in `backend/requirements/` | Beril |

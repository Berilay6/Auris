# backend/auris/analysis

Code: `backend/auris/analysis/` (parsers, metrics, comparison, alerts) and any
code that reads SUMO output files (`edgedata-output.xml`, later
`fcd-output.xml`) · Architecture decision: HLD MK6 (server-side
aggregation), §3.4.4 (AS5 writes, AS6 reads), §3.7.3 (broken output), R8

## Rules

- Read `edgedata-output.xml` only with
  `auris.analysis.parsers.edgedata_parser.parse_edgedata()`. Never parse it
  with your own `ElementTree` code. Build the path with
  `DataLayout.job_dir(job_id) / EDGEDATA_OUTPUT_FILE`.
- Read every SUMO XML output with `defusedxml` and `forbid_dtd=True`
  (`defusedxml.ElementTree.iterparse` for large files). Never use plain
  `xml.etree` for these files. New parsers (for example `fcd_parser.py`)
  follow the same rule.
- AS6 only reads `jobs/<id>/`. Parsers never write, move or delete files there.
- A missing, empty, truncated or malformed output file raises
  `OutputParseError` (a `ValueError`). Never return a partial result. Code
  that catches it marks the job FAILED (HLD §3.7.3). Error messages hold only
  the file name and the line/column, never the full path or file content.
- Every measured value is optional on its own. A missing attribute is `None`,
  never 0: empty edges have no speed, density, timeLoss or traveltime, and
  jammed edges can have vehicles but no `traveltime`. `metrics.py` must not
  silently drop jammed edges from averages; use `timeLoss`/`waitingTime` or
  an explicit fallback.
- The parser converts speed to km/h (`speed_kmh`, with `ms_to_kmh`). SUMO m/s
  never leaves the parser. Units of the other fields are in the
  `EdgeMeasurement` docstring.
- Parser results are frozen dataclasses (`EdgeDataOutput`), not domain models.
  Raw interval × edge rows are never written to a file or sent by the API;
  the client gets only `MetricResult` built by `metrics.py` (MK6). A time
  series for R9 becomes a field of `MetricResult`.
- Internal edges (ids starting with `:`) are kept apart in `internal_edges`
  and are never segments. `edgedata.add.xml` keeps `withInternal="false"`:
  internal edges are not segments (`network.md`), have no GeoJSON geometry,
  and junction delay is already measured on the approach edge
  (`waitingTime`/`timeLoss`).
- Never hard-code the number or length of intervals; read them from the file.
  The time window is selectable (R7), and the 10-minute integration run gives
  2 intervals.

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-12-13 | SCRUM-35 | `edgedata-output.xml` is read only with `parse_edgedata()`; path from `DataLayout` and `EDGEDATA_OUTPUT_FILE` | Beril |
| 2026-12-13 | SCRUM-35 | SUMO XML outputs are read with `defusedxml` (`forbid_dtd=True`); `defusedxml==0.7.1` in `base.txt` | Beril |
| 2026-12-13 | SCRUM-35 | Broken or missing output raises `OutputParseError(ValueError)`, no partial result; the job becomes FAILED | Beril |
| 2026-12-13 | SCRUM-35 | Each value optional, missing = `None`; jammed edges have no `traveltime`; metrics must not drop them silently | Beril |
| 2026-12-13 | SCRUM-35 | Parser returns speed in km/h (`speed_kmh`) | Beril |
| 2026-12-13 | SCRUM-35 | Parser output is frozen dataclasses, never sent by the API; only `MetricResult` goes to the client (MK6) | Beril |
| 2026-12-13 | SCRUM-35 | Internal `:` edges kept apart, not segments; reasons for `withInternal="false"` recorded | Beril |
| 2026-12-13 | SCRUM-35 | Interval count and length are read from the file, never hard-coded (R7) | Beril |

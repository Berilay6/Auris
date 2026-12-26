# backend/auris/network (base network)

Code: `backend/auris/network/`, `backend/auris/cli/bootstrap_network.py`,
`backend/auris/cli/build_base_network.py`,
`config/sumo/netconvert.netccfg`, `config/sumo/osm-speeds.typ.xml`,
`config/pilot_region.yaml`, `auris-data/base_network/` ·
Architecture decisions: HLD MK2 (immutable base network), TH3 / R5 (checksum)

The base network `auris-data/base_network/base.net.xml` is built once from the
OSM snapshot and never changes during normal use. Every scenario works on its
own copy. `manifest.json` (and legacy `*.meta.json`) holds SHA-256 checksums of the network and of every
input, so anyone can check that the network is the agreed one.

## Rules

- Initialize `base_network/` with `python -m auris.cli.bootstrap_network`
  (OSM download → `netconvert` → `manifest.json`), or rebuild from an existing
  `.osm` with `python -m auris.cli.build_base_network`. Never edit generated
  files by hand or overwrite existing `base_network/` files without `--force`.
  Commit `*.osm`, `base.net.xml`, `manifest.json` and `*.meta.json` together.
- Read the canonical base-network SHA-256 (`base_network.sha256`) and provenance
  metadata (boundary, OSM snapshot/download dates, ODbL attribution, OSMnx and
  SUMO versions) from `auris-data/base_network/manifest.json`. Keep `*.meta.json`
  files alongside it for backwards compatibility.
- Files in `auris-data/base_network/` are `-text` in `.gitattributes`. Write
  generated text with LF line endings only (`atomic_write_text` /
  `atomic_write_json`); never use `Path.write_text`, which writes CRLF on Windows.
- Hash generated data files (`.osm`, `.net.xml`) with `sha256_of` (raw bytes).
  Hash hand-edited config files (`.netccfg`, `.yaml`, `.typ.xml`) with
  `sha256_of_text` (CRLF normalized to LF). Never hash a config file's raw
  bytes: the result would differ between Windows and Linux checkouts.
- The pilot region boundary exists only in `config/pilot_region.yaml`. Never
  write coordinates into `netconvert.netccfg`. `build_base_network` passes the
  unbuffered polygon with `--keep-edges.in-geo-boundary` (`buffer_m` is only
  for the OSM download).
- Untagged OSM ways get their speed from `config/sumo/osm-speeds.typ.xml`
  (11.18 m/s = 25 mph, NYC default), loaded after SUMO's
  `osmNetconvert.typ.xml`. To add a road type, copy its line from
  `osmNetconvert.typ.xml` and change only `speed`. Ways with an OSM `maxspeed`
  tag keep their tagged speed.
- Keep `highway.primary_link` (connectors, slip lanes) in the network. Do not
  add it to `remove-edges.by-type`: the base network must show the real slip
  lanes, or R3 SLIP_LANE_ADDITION results are wrong.
- A "segment" in KPIs, the heatmap and R18 is one SUMO edge: one direction of
  one block. Internal (junction) edges are not segments. The pilot network has
  101 segments.
- Junctions on the region boundary that are not strongly connected are entry
  or exit points (one-way street ends). Handle them in demand generation
  (`randomTrips --validate`, later TAZ sources and sinks), never by extending
  the map or deleting the edges.
- After any change to the network inputs, regenerate the network, check the
  netconvert warnings in the meta file and open it in `sumo-gui`
  (`--gui`). Write the new edge count and sha256 in the Jira task.
- Convert `base.net.xml` to WGS84 GeoJSON only with
  `auris.network.geojson_exporter.net_to_network_layers()` (`{edges, nodes}` in
  one `sumolib` read; `net_to_geojson()` returns `edges` only). Edge properties
  carry both S1 keys (`edgeId`, `lanes`, `speed`, `speedKmh`) and domain keys
  (`laneCount`, `speedLimit` in km/h); node properties carry `nodeId`,
  `junctionType` (`TRAFFIC_LIGHT`, `PRIORITY`, `ROUNDABOUT`, `DEAD_END`),
  `incomingEdges` and `outgoingEdges` (internal `:` junctions excluded).
- `python -m auris.cli.export_geojson` is for manual inspection only and
  requires `--output`. Never give it a default path inside the repo; the
  frontend reads `GET /api/network`, not a file.
- Build and delete per-scenario working network copies only with
  `auris.network.copy_manager.CopyManager` (`create_working_copy`,
  `delete_working_copy`, constants `MODIFIED_NETWORK_FILE`,
  `MODIFIED_NETWORK_META_FILE`). Every run verifies `base.net.xml` against
  `manifest.json` (`base_network.sha256`), writes a fresh atomic
  `scenarios/<id>/modified.net.xml` plus `modified.net.xml.meta.json`
  (`WorkingCopyMeta` with `baseNetworkSha256`), and never writes inside
  `base_network/` (HLD MK2, §3.5.2, §3.6.3).

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-11-29 | SCRUM-6 | `base.net.xml` is generated only by `build_base_network` and committed with its meta file | Beril |
| 2026-11-29 | SCRUM-6 | Base network files are `-text` and written with LF; config checksums use `sha256_of_text` (A3, A8) | Beril |
| 2026-11-29 | SCRUM-6 | Pilot boundary only in `pilot_region.yaml`, passed to netconvert by the script (A9) | Beril |
| 2026-11-29 | SCRUM-6 | Untagged roads get 11.18 m/s from `osm-speeds.typ.xml` (A1) | Beril |
| 2026-11-29 | SCRUM-6 | `highway.primary_link` stays in the network (A7) | Beril |
| 2026-11-29 | SCRUM-6 | Segment = SUMO edge (one direction of one block); pilot network: 101 (A5) | Beril |
| 2026-11-29 | SCRUM-6 | Boundary junctions that are not strongly connected are accepted; handled in demand generation (A6) | Beril |
| 2026-12-14 | SCRUM-30 | Unified OSM download, netconvert and manifest write in `auris.network.bootstrap` (`cli.bootstrap_network`); `--force` required to overwrite | Yankı |
| 2026-12-14 | SCRUM-30 | Added `base_network/manifest.json` (HLD §3.4.4) as canonical checksum and audit record alongside legacy `*.meta.json` | Yankı |
| 2026-12-14 | SCRUM-31 | `geojson_exporter.net_to_network_layers()` exports both `edges` (101) and `nodes` (57, `JunctionType` values) in one `sumolib` pass | Yankı |
| 2026-12-14 | SCRUM-32 | Per-scenario working copies (`scenarios/<id>/modified.net.xml` + `.meta.json` with `baseNetworkSha256`) are regenerated atomically from verified `base.net.xml` via `CopyManager` | Yankı |
| 2026-12-26 | SCRUM-33 | `export_geojson` requires `--output` and never writes into `frontend/public` | Yankı |

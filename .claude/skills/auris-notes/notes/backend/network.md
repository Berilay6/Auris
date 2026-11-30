# backend/auris/network (base network)

Code: `backend/auris/network/`, `backend/auris/cli/build_base_network.py`,
`config/sumo/netconvert.netccfg`, `config/sumo/osm-speeds.typ.xml`,
`config/pilot_region.yaml`, `auris-data/base_network/` ·
Architecture decisions: HLD MK2 (immutable base network), TH3 / R5 (checksum)

The base network `auris-data/base_network/base.net.xml` is built once from the
OSM snapshot and never changes during normal use. Every scenario works on its
own copy. Its `.meta.json` holds SHA-256 checksums of the network and of every
input, so anyone can check that the network is the agreed one.

## Rules

- Generate `base.net.xml` only with `python -m auris.cli.build_base_network`.
  Never edit it by hand or open and save it in an editor. Commit it together
  with its `.meta.json`.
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

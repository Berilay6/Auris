# frontend/src/components/map

Code: `frontend/src/components/map/`, `frontend/src/constants/mapConfig.js` ·
Related: `frontend/src/components/common/DataSourcesPopover.jsx`,
HLD §3.5.4 (data licence attribution)

## Rules

- The map's data attribution comes only from `MAP_ATTRIBUTION` in
  `frontend/src/constants/mapConfig.js`, in English:
  "© OpenStreetMap contributors (ODbL) · Traffic counts: NYC Open Data", with links.
  Never hard-code attribution text in a component. When the map shows a new
  data source, add it to `MAP_ATTRIBUTION` and to `DataSourcesPopover`.
- The SUMO base network (edges and junctions) comes only from
  `GET /api/network`. Never add a static network file (for example
  `frontend/public/*.geojson`) or read `base.net.xml` output in the frontend.
- `MapDashboardScreen` loads the network once with `useNetwork()` and passes
  `{edges, nodes}` down as the `sumoNetwork` prop. Map layers never request
  data; they draw the lists from `utils/networkLayers.js`
  (`featuresToEdges`, `featuresToNodes`). New layers that need the network
  (for example SCRUM-36 selection) take it from the same prop.
- Pane order: OSM base map in `overlayPane` (400), SUMO edges in
  `sumo-network` (450), junction dots in `sumo-junctions` (460), Leaflet
  markers (600). Junction dots are display only (`interactive={false}`) until
  junction selection is built.

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-12-22 | SCRUM-37 | Map attribution is English and comes only from `MAP_ATTRIBUTION`; the About box lists the same sources | Beril |
| 2026-12-26 | SCRUM-33 | The map network comes only from `GET /api/network`; the static `network.geojson` was removed | Yankı |
| 2026-12-26 | SCRUM-33 | The screen loads the network with `useNetwork` and passes `sumoNetwork` to the layers; layers never fetch | Yankı |
| 2026-12-26 | SCRUM-33 | Junctions are small non-interactive dots in the `sumo-junctions` pane (z-index 460, above edges at 450) | Yankı |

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

## Decision log

| Date | Task | Decision | Who |
|---|---|---|---|
| 2026-12-22 | SCRUM-37 | Map attribution is English and comes only from `MAP_ATTRIBUTION`; the About box lists the same sources | Beril |

// Pilot region: Manhattan, Lexington Ave, 49th–61st St (Park Ave – 3rd Ave)
// Source: config/pilot_region.yaml and auris-data/base_network/midtown_east.osm
export const PILOT_REGION = {
  id: 'midtown_east',
  label: 'Pilot Bölge: Lexington Ave (49th–61st St), NYC',
  // Grid-aligned polygon [lat, lon]
  boundary: [
    [40.764299, -73.969033], // Park Ave & E 61st St
    [40.762812, -73.965559], // 3rd Ave & E 61st St
    [40.755086, -73.971186], // 3rd Ave & E 49th St
    [40.756583, -73.974676], // Park Ave & E 49th St
  ],
  center: [40.759695, -73.970114],
  zoom: 16,
};

// Data licence attribution shown in the Leaflet attribution control.
// OpenStreetMap data is ODbL 1.0; the wording matches manifest.json `source.attribution`.
export const OSM_COPYRIGHT_URL = 'https://www.openstreetmap.org/copyright';
export const NYC_OPEN_DATA_URL = 'https://opendata.cityofnewyork.us/';

export const MAP_ATTRIBUTION =
  `&copy; <a href="${OSM_COPYRIGHT_URL}" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors (ODbL)` +
  ` · Traffic counts: <a href="${NYC_OPEN_DATA_URL}" target="_blank" rel="noopener noreferrer">NYC Open Data</a>`;

// City block fill; drawn under the roads, which separate the blocks
export const PILOT_BLOCK_FILL_STYLE = {
  stroke: false,
  fill: true,
  fillColor: '#d3dae4',
  fillOpacity: 0.95,
};

// Dashed outer boundary of the pilot region
export const PILOT_BOUNDARY_STYLE = {
  color: '#0f1f3d',
  weight: 2.2,
  dashArray: '6 6',
  fill: false,
};

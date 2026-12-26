import { getNetwork } from '../api/networkApi.js';

/**
 * Turns the GeoJSON layers of GET /api/network into lists that the map layers
 * draw (SCRUM-21, SCRUM-33).
 *
 * Display only: coordinates are reordered from GeoJSON [lon, lat] to Leaflet
 * [lat, lon]; nothing is computed on the client.
 */

/** GeoJSON [lon, lat] → Leaflet [lat, lon] */
function toLatLng([lon, lat]) {
  return [lat, lon];
}

function lineToLatLngs(geometry) {
  if (!geometry) return [];
  if (geometry.type === 'LineString') return geometry.coordinates.map(toLatLng);
  if (geometry.type === 'MultiLineString') {
    return geometry.coordinates.map((line) => line.map(toLatLng));
  }
  return [];
}

/**
 * The `edges` FeatureCollection as a list of drawable edges:
 * `{ id, type: 'edge', ...properties, edgeId, positions }`.
 * Edges without a line geometry are left out.
 */
export function featuresToEdges(featureCollection) {
  return (featureCollection?.features ?? [])
    .map((f) => {
      const edgeId = String(f.properties?.edgeId ?? f.id);
      return {
        id: edgeId,
        type: 'edge',
        ...f.properties,
        edgeId,
        positions: lineToLatLngs(f.geometry),
      };
    })
    .filter((e) => e.positions.length > 0);
}

/**
 * The `nodes` FeatureCollection as a list of drawable junctions:
 * `{ id, type: 'node', ...properties, nodeId, position }`.
 * Junctions without a point geometry are left out.
 */
export function featuresToNodes(featureCollection) {
  return (featureCollection?.features ?? [])
    .filter((f) => f.geometry?.type === 'Point' && Array.isArray(f.geometry.coordinates))
    .map((f) => {
      const nodeId = String(f.properties?.nodeId ?? f.id);
      return {
        id: nodeId,
        type: 'node',
        ...f.properties,
        nodeId,
        position: toLatLng(f.geometry.coordinates),
      };
    });
}

/**
 * Loads the base network from the backend and returns `{ edges, nodes }` as
 * drawable lists. Throws the `ApiError` of `getNetwork()` unchanged.
 */
export async function loadNetworkLayers() {
  const body = await getNetwork();
  return {
    edges: featuresToEdges(body.edges),
    nodes: featuresToNodes(body.nodes),
  };
}

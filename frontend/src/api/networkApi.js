import { get } from './client.js';

/**
 * Reads the base road network.
 *
 * Resolves with `{ edges, nodes }`, two GeoJSON FeatureCollections. Throws
 * `ApiError` with code `BASE_NETWORK_MISSING` or `BASE_NETWORK_CORRUPT`
 * (HTTP 503) when the network cannot be loaded.
 */
export function getNetwork() {
  return get('/network');
}

/**
 * Reads the cold-start readiness of the backend.
 *
 * Resolves with
 * `{ baseNetwork: 'ok'|'missing'|'corrupt', demand: { [window]: 'ok'|'missing' },
 *    queue: 'ok'|'down', breakerOpen: boolean, diskLow: boolean }`.
 * The endpoint answers HTTP 200 even when data is missing, so the caller must
 * read the body. It throws `ApiError` only when the API itself fails.
 *
 * Never poll it: every call hashes the base network. Only `useSystemStatus` calls it.
 */
export function getSystemStatus() {
  return get('/system/status');
}

import { get } from './client.js';

/**
 * Reads the cold-start readiness of the backend.
 *
 * Resolves with
 * `{ baseNetwork: 'ok'|'missing'|'corrupt', demand: { [window]: 'ok'|'missing' },
 *    queue: 'ok'|'down', breakerOpen: boolean, diskLow: boolean }`.
 * The endpoint answers HTTP 200 even when data is missing, so the caller must
 * read the body. It throws `ApiError` only when the API itself fails.
 */
export function fetchSystemStatus() {
  return get('/system/status');
}

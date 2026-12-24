import { get } from './client.js';

/**
 * Reads the metrics of a COMPLETED job (fields: docs/api/openapi.md).
 *
 * Any other job has no result. Then it throws `ApiError` with code
 * `RESULT_NOT_READY` (waiting or running), `JOB_FAILED` or `JOB_NOT_FOUND`.
 */
export function getResult(jobId) {
  return get(`/results/${encodeURIComponent(jobId)}`);
}

/**
 * Reads the result of today's network without interventions, in the same form.
 *
 * `timeRange` is `{ start: '07:00', end: '09:00' }`; without it the backend
 * uses the morning peak. Each time range has its own baseline; throws
 * `ApiError` `BASELINE_NOT_READY` when it was not produced yet.
 */
export function getBaselineResult(timeRange) {
  const query = timeRange
    ? `?${new URLSearchParams({ start: timeRange.start, end: timeRange.end })}`
    : '';
  return get(`/results/baseline${query}`);
}

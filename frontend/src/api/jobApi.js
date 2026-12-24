import { get, post } from './client.js';

/**
 * Checks the scenario and puts a simulation job in the queue (HTTP 202).
 *
 * `timeRange` is `{ start: '07:00', end: '09:00' }`; without it the backend
 * uses the morning peak. Resolves with `{ jobId, status, activeJobId, baselineRun }`:
 * - `activeJobId`: the job that was already waiting or running, or null.
 * - `baselineRun`: true when the scenario has no interventions.
 *
 * When a check refuses the scenario (HTTP 400), no job is created and the
 * `ApiError` carries the reason: `error.body.failedCheck`, `error.body.isolatedNodes`.
 */
export function startSimulation(scenarioId, timeRange) {
  return post('/simulate', { scenarioId, timeRange });
}

/**
 * Reads a job: `{ jobId, scenarioId, status, createdAt, startedAt, finishedAt, error }`.
 *
 * A FAILED job is not an `ApiError`: `status` is 'FAILED' and `error` is
 * `{ code, message }` with one of `JOB_ERROR_CODES`.
 */
export function getJob(jobId) {
  return get(`/jobs/${encodeURIComponent(jobId)}`);
}

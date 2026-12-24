// Error codes of the REST API contract (docs/api/openapi.md, section 5 and
// "GET /api/jobs/{jobId}"). tests/constants/errorCodes.test.js compares both
// lists with that document. Compare `ApiError.code` with these constants;
// never decide by the message text.

/** `code` of an HTTP error body (`ApiError.code`). */
export const ERROR_CODES = Object.freeze({
  // 400: the request is wrong; the body also has failedCheck and isolatedNodes
  INVALID_REQUEST: 'INVALID_REQUEST',
  INVALID_INTERVENTION: 'INVALID_INTERVENTION',
  ISOLATED_NODES: 'ISOLATED_NODES',
  NETCONVERT_FAILED: 'NETCONVERT_FAILED',
  // 404: the requested thing does not exist
  SCENARIO_NOT_FOUND: 'SCENARIO_NOT_FOUND',
  INTERVENTION_NOT_FOUND: 'INTERVENTION_NOT_FOUND',
  JOB_NOT_FOUND: 'JOB_NOT_FOUND',
  NO_ACTIVE_SCENARIO: 'NO_ACTIVE_SCENARIO',
  BASELINE_NOT_READY: 'BASELINE_NOT_READY',
  // 409: the current state does not allow the request
  DEMAND_NOT_READY: 'DEMAND_NOT_READY',
  RESULT_NOT_READY: 'RESULT_NOT_READY',
  JOB_FAILED: 'JOB_FAILED',
  // 503: the server is not ready
  BASE_NETWORK_MISSING: 'BASE_NETWORK_MISSING',
  BASE_NETWORK_CORRUPT: 'BASE_NETWORK_CORRUPT',
  DISK_LOW: 'DISK_LOW',
  QUEUE_UNAVAILABLE: 'QUEUE_UNAVAILABLE',
  CIRCUIT_BREAKER_OPEN: 'CIRCUIT_BREAKER_OPEN',
});

/** `error.code` of a FAILED job. The job request itself answers HTTP 200. */
export const JOB_ERROR_CODES = Object.freeze({
  SIMULATION_TIMEOUT: 'SIMULATION_TIMEOUT',
  SUMO_FAILED: 'SUMO_FAILED',
  OUTPUT_PARSE_FAILED: 'OUTPUT_PARSE_FAILED',
  WORKER_INTERRUPTED: 'WORKER_INTERRUPTED',
});

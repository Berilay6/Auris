/**
 * Small HTTP client for the Auris backend.
 *
 * All requests use paths that start with /api. Vite (in development) and
 * Nginx (in Docker) forward these requests to the FastAPI backend, so this
 * code never needs the backend host name.
 */

const API_PREFIX = '/api';

/**
 * Error for a failed API request.
 * - `status` is the HTTP status code, or null if no response was received.
 * - `body` is the unchanged JSON error body of the backend
 *   (`{ code, message, suggestion }`; HTTP 400 adds `failedCheck` and
 *   `isolatedNodes`), or null if the response was not a JSON object.
 * - `code` is `body.code`, one of `ERROR_CODES` (constants/errorCodes.js), or
 *   null. Decide by `code`, never by `message`.
 */
export class ApiError extends Error {
  constructor(message, status = null, body = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.body = body;
    this.code = body?.code ?? null;
  }
}

/** Reads a JSON error body; null for anything else, such as an Nginx HTML page. */
async function readErrorBody(response) {
  try {
    const body = await response.json();
    return body !== null && typeof body === 'object' && !Array.isArray(body) ? body : null;
  } catch {
    return null;
  }
}

async function request(method, path, body) {
  const url = API_PREFIX + path;
  const options = { method };
  if (body !== undefined) {
    options.headers = { 'Content-Type': 'application/json' };
    options.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(url, options);
  } catch {
    // fetch() rejects only when no HTTP response arrives at all.
    throw new ApiError(`Cannot reach the backend: ${method} ${url}`);
  }

  if (!response.ok) {
    const errorBody = await readErrorBody(response);
    throw new ApiError(
      errorBody?.message ?? `API request failed: ${method} ${url} (${response.status})`,
      response.status,
      errorBody,
    );
  }

  return response.json();
}

/** Sends a GET request and returns the parsed JSON body. */
export function get(path) {
  return request('GET', path);
}

/** Sends a POST request with a JSON body and returns the parsed JSON body. */
export function post(path, body) {
  return request('POST', path, body);
}

/** Sends a DELETE request and returns the parsed JSON body (`delete` is a reserved word). */
export function del(path) {
  return request('DELETE', path);
}

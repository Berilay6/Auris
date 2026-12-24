import { del, get, post } from './client.js';

// A scenario is `{ scenarioId, name, description, scenarioType, createdAt, interventions }`.
// Every function here resolves with the whole scenario.

const scenarioPath = (scenarioId) => `/scenarios/${encodeURIComponent(scenarioId)}`;

/** Creates an empty scenario and makes it the active one. `description` is optional. */
export function createScenario({ name, description }) {
  return post('/scenarios', { name, description });
}

/** Reads the active scenario. Throws `ApiError` `NO_ACTIVE_SCENARIO` before the first one exists. */
export function getActiveScenario() {
  return get('/scenarios/active');
}

/**
 * Adds one intervention; it is the last item of the returned scenario.
 * `intervention` is `{ interventionType, targetElementId, params }`. The server
 * creates its id and checks the values.
 */
export function addIntervention(scenarioId, intervention) {
  return post(`${scenarioPath(scenarioId)}/interventions`, intervention);
}

/** Removes one intervention and resolves with the scenario without it. */
export function removeIntervention(scenarioId, interventionId) {
  return del(`${scenarioPath(scenarioId)}/interventions/${encodeURIComponent(interventionId)}`);
}

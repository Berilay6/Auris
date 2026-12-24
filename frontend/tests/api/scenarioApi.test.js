import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  addIntervention,
  createScenario,
  getActiveScenario,
  removeIntervention,
} from '../../src/api/scenarioApi.js';
import { ERROR_CODES } from '../../src/constants/errorCodes.js';
import { mockFetch } from '../helpers/mockFetch.js';

const scenario = {
  scenarioId: '5b4c1e30-9d6f-4a4c-9b3e-2fa08c7d6e5f',
  name: 'Night test',
  description: '',
  scenarioType: 'INTERVENTION',
  createdAt: '2026-12-23T09:00:00Z',
  interventions: [],
};
const PATH = `/api/scenarios/${scenario.scenarioId}`;

const postOptions = (body) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

test('createScenario posts the name and the description', async (t) => {
  const calls = mockFetch(t, () => Response.json(scenario, { status: 201 }));
  const input = { name: 'Night test', description: 'Fewer lanes at night.' };

  assert.deepEqual(await createScenario(input), scenario);
  assert.deepEqual(calls(), [['/api/scenarios', postOptions(input)]]);
});

test('createScenario leaves out a missing description', async (t) => {
  const calls = mockFetch(t, () => Response.json(scenario, { status: 201 }));

  await createScenario({ name: 'Night test' });
  assert.deepEqual(calls(), [['/api/scenarios', postOptions({ name: 'Night test' })]]);
});

test('getActiveScenario reads the active scenario', async (t) => {
  const calls = mockFetch(t, () => Response.json(scenario));

  assert.deepEqual(await getActiveScenario(), scenario);
  assert.deepEqual(calls(), [['/api/scenarios/active', { method: 'GET' }]]);
});

test('getActiveScenario throws NO_ACTIVE_SCENARIO when there is none', async (t) => {
  mockFetch(t, () => Response.json({ code: 'NO_ACTIVE_SCENARIO' }, { status: 404 }));

  await assert.rejects(getActiveScenario(), { status: 404, code: ERROR_CODES.NO_ACTIVE_SCENARIO });
});

test('addIntervention posts the intervention and returns the whole scenario', async (t) => {
  const calls = mockFetch(t, () => Response.json(scenario, { status: 201 }));
  const intervention = {
    interventionType: 'LANE_CLOSURE_OR_ADDITION',
    targetElementId: '-388696206#2',
    params: { laneCount: 1 },
  };

  assert.deepEqual(await addIntervention(scenario.scenarioId, intervention), scenario);
  assert.deepEqual(calls(), [[`${PATH}/interventions`, postOptions(intervention)]]);
});

test('removeIntervention sends DELETE and returns the whole scenario', async (t) => {
  const calls = mockFetch(t, () => Response.json(scenario));
  const interventionId = '1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d';

  assert.deepEqual(await removeIntervention(scenario.scenarioId, interventionId), scenario);
  assert.deepEqual(calls(), [[`${PATH}/interventions/${interventionId}`, { method: 'DELETE' }]]);
});

test('ids cannot change the request path', async (t) => {
  const calls = mockFetch(t, () => Response.json(scenario));

  await removeIntervention('a/b', '../c?d#e');
  assert.equal(calls()[0][0], '/api/scenarios/a%2Fb/interventions/..%2Fc%3Fd%23e');
});

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { getJob, startSimulation } from '../../src/api/jobApi.js';
import { ERROR_CODES, JOB_ERROR_CODES } from '../../src/constants/errorCodes.js';
import { mockFetch } from '../helpers/mockFetch.js';

const SCENARIO_ID = '3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d';
const JOB_ID = '5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b';
const accepted = { jobId: JOB_ID, status: 'PENDING', activeJobId: null, baselineRun: false };

for (const [name, timeRange, sentBody] of [
  [
    'with a time range',
    { start: '11:00', end: '13:00' },
    { scenarioId: SCENARIO_ID, timeRange: { start: '11:00', end: '13:00' } },
  ],
  ['without a time range', undefined, { scenarioId: SCENARIO_ID }],
]) {
  test(`startSimulation ${name} returns the whole 202 body`, async (t) => {
    const calls = mockFetch(t, () => Response.json(accepted, { status: 202 }));

    assert.deepEqual(await startSimulation(SCENARIO_ID, timeRange), accepted);
    const [[url, options]] = calls();
    assert.equal(url, '/api/simulate');
    assert.equal(options.method, 'POST');
    assert.deepEqual(JSON.parse(options.body), sentBody);
  });
}

test('startSimulation keeps the reason of a refused scenario and sends one request', async (t) => {
  const body = {
    code: 'ISOLATED_NODES',
    message: 'The interventions cut off part of the network.',
    suggestion: 'Undo the intervention.',
    failedCheck: 'CONNECTIVITY',
    isolatedNodes: ['42432847', '42432856'],
  };
  const calls = mockFetch(t, () => Response.json(body, { status: 400 }));

  await assert.rejects(startSimulation(SCENARIO_ID), {
    status: 400,
    code: ERROR_CODES.ISOLATED_NODES,
    body,
  });
  assert.equal(calls().length, 1);
});

test('getJob returns a FAILED job instead of throwing', async (t) => {
  const job = {
    jobId: JOB_ID,
    scenarioId: SCENARIO_ID,
    status: 'FAILED',
    createdAt: '2026-12-23T09:00:00Z',
    startedAt: '2026-12-23T09:00:02Z',
    finishedAt: '2026-12-23T09:03:02Z',
    error: { code: JOB_ERROR_CODES.SIMULATION_TIMEOUT, message: 'The run took too long.' },
  };
  const calls = mockFetch(t, () => Response.json(job));

  assert.deepEqual(await getJob(JOB_ID), job);
  assert.deepEqual(calls(), [[`/api/jobs/${JOB_ID}`, { method: 'GET' }]]);
});

test('getJob throws JOB_NOT_FOUND for an unknown job', async (t) => {
  mockFetch(t, () => Response.json({ code: 'JOB_NOT_FOUND' }, { status: 404 }));

  await assert.rejects(getJob(JOB_ID), { status: 404, code: ERROR_CODES.JOB_NOT_FOUND });
});

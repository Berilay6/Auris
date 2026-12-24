import assert from 'node:assert/strict';
import { test } from 'node:test';

import { getBaselineResult, getResult } from '../../src/api/resultApi.js';
import { ERROR_CODES } from '../../src/constants/errorCodes.js';
import { mockFetch } from '../helpers/mockFetch.js';

const JOB_ID = '5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b';

test('getResult returns the result unchanged, null values included', async (t) => {
  const result = {
    jobId: JOB_ID,
    averageDelay: 46.0,
    densityMap: { '588157336#0': 48.0, '375165664#0': null },
    queueLengthMap: null,
  };
  const calls = mockFetch(t, () => Response.json(result));

  assert.deepEqual(await getResult(JOB_ID), result);
  assert.deepEqual(calls(), [[`/api/results/${JOB_ID}`, { method: 'GET' }]]);
});

for (const [status, code, message] of [
  [409, ERROR_CODES.RESULT_NOT_READY, 'The simulation has not finished yet.'],
  [409, ERROR_CODES.JOB_FAILED, 'The simulation failed, so it has no result.'],
  [404, ERROR_CODES.JOB_NOT_FOUND, 'The simulation job does not exist.'],
]) {
  test(`getResult throws ${code} with the text of the backend`, async (t) => {
    mockFetch(t, () => Response.json({ code, message, suggestion: '' }, { status }));

    await assert.rejects(getResult(JOB_ID), { name: 'ApiError', status, code, message });
  });
}

test('getBaselineResult sends the time range as start and end', async (t) => {
  const calls = mockFetch(t, () => Response.json({ comparison: null }));

  assert.deepEqual(await getBaselineResult({ start: '11:00', end: '13:00' }), { comparison: null });
  const url = new URL(calls()[0][0], 'http://test');
  assert.equal(url.pathname, '/api/results/baseline');
  assert.deepEqual([...url.searchParams], [['start', '11:00'], ['end', '13:00']]);
});

test('getBaselineResult without a time range sends no query', async (t) => {
  const calls = mockFetch(t, () => Response.json({ comparison: null }));

  await getBaselineResult();
  assert.equal(calls()[0][0], '/api/results/baseline');
});

test('getBaselineResult throws BASELINE_NOT_READY when it is missing', async (t) => {
  mockFetch(t, () => Response.json({ code: 'BASELINE_NOT_READY' }, { status: 404 }));

  await assert.rejects(getBaselineResult(), { status: 404, code: ERROR_CODES.BASELINE_NOT_READY });
});

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { getNetwork, getSystemStatus } from '../../src/api/networkApi.js';
import { ERROR_CODES } from '../../src/constants/errorCodes.js';
import { mockFetch } from '../helpers/mockFetch.js';

test('getNetwork reads /api/network', async (t) => {
  const body = {
    edges: { type: 'FeatureCollection', features: [] },
    nodes: { type: 'FeatureCollection', features: [] },
  };
  const calls = mockFetch(t, () => Response.json(body));

  assert.deepEqual(await getNetwork(), body);
  assert.deepEqual(calls(), [['/api/network', { method: 'GET' }]]);
});

test('getNetwork passes on the 503 of a missing base network', async (t) => {
  const body = {
    code: 'BASE_NETWORK_MISSING',
    message: 'Base network files are missing; map cannot be loaded.',
    suggestion: 'Run `python -m auris.cli.bootstrap_network`.',
  };
  mockFetch(t, () => Response.json(body, { status: 503 }));

  await assert.rejects(getNetwork(), {
    status: 503,
    code: ERROR_CODES.BASE_NETWORK_MISSING,
    body,
  });
});

test('getSystemStatus reads /api/system/status and returns the body unchanged', async (t) => {
  const body = {
    baseNetwork: 'missing',
    demand: { '07:00-09:00': 'missing' },
    queue: 'ok',
    breakerOpen: false,
    diskLow: false,
  };
  const calls = mockFetch(t, () => Response.json(body));

  assert.deepEqual(await getSystemStatus(), body);
  assert.deepEqual(calls(), [['/api/system/status', { method: 'GET' }]]);
});

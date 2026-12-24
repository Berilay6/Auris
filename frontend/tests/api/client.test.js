import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ApiError, del, get, post } from '../../src/api/client.js';
import { mockFetch } from '../helpers/mockFetch.js';

const isolatedNodesBody = {
  code: 'ISOLATED_NODES',
  message: 'The interventions cut off part of the network.',
  suggestion: 'Undo the intervention.',
  failedCheck: 'CONNECTIVITY',
  isolatedNodes: ['42432847', '42432856'],
};

test('get, post and del send the method, the /api path and the JSON body', async (t) => {
  const calls = mockFetch(t, () => Response.json({ ok: true }));

  assert.deepEqual(await get('/a'), { ok: true });
  assert.deepEqual(await post('/b', { x: 1 }), { ok: true });
  assert.deepEqual(await del('/c'), { ok: true });

  assert.deepEqual(
    calls(),
    [
      ['/api/a', { method: 'GET' }],
      [
        '/api/b',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: '{"x":1}',
        },
      ],
      ['/api/c', { method: 'DELETE' }],
    ],
  );
});

test('an HTTP 400 keeps every field of the error body', async (t) => {
  mockFetch(t, () => Response.json(isolatedNodesBody, { status: 400 }));

  await assert.rejects(post('/simulate', {}), (error) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.status, 400);
    assert.equal(error.code, 'ISOLATED_NODES');
    assert.equal(error.message, isolatedNodesBody.message);
    assert.deepEqual(error.body, isolatedNodesBody);
    return true;
  });
});

for (const [name, respond] of [
  ['an HTML page', () => new Response('<html>502 Bad Gateway</html>', { status: 502 })],
  ['an empty body', () => new Response(null, { status: 502 })],
  ['JSON null', () => Response.json(null, { status: 502 })],
  ['a JSON list', () => Response.json(['x'], { status: 502 })],
]) {
  test(`an error with ${name} still gives an ApiError with the status`, async (t) => {
    mockFetch(t, respond);

    await assert.rejects(get('/network'), {
      name: 'ApiError',
      message: 'API request failed: GET /api/network (502)',
      status: 502,
      body: null,
      code: null,
    });
  });
}

test('a JSON error without a code keeps the body, and code is null', async (t) => {
  mockFetch(t, () => Response.json({ detail: 'Not Found' }, { status: 404 }));

  await assert.rejects(get('/unknown'), {
    message: 'API request failed: GET /api/unknown (404)',
    status: 404,
    body: { detail: 'Not Found' },
    code: null,
  });
});

test('no response at all gives status null and is not retried', async (t) => {
  const calls = mockFetch(t, () => {
    throw new TypeError('fetch failed');
  });

  await assert.rejects(get('/network'), {
    name: 'ApiError',
    status: null,
    body: null,
    code: null,
  });
  assert.equal(calls().length, 1);
});

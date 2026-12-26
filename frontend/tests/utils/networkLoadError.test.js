import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ApiError } from '../../src/api/client.js';
import {
  BACKEND_LOG_COMMAND,
  BOOTSTRAP_COMMAND,
  REBUILD_COMMAND,
} from '../../src/constants/systemStatus.js';
import { BACKEND_UNREACHABLE, describeNetworkError } from '../../src/utils/networkLoadError.js';

test('no response at all means the backend is unreachable', () => {
  const error = new ApiError('Cannot reach the backend: GET /api/network');

  assert.deepEqual(describeNetworkError(error), BACKEND_UNREACHABLE);
});

test('an Nginx 502 page without a JSON body also means the backend is unreachable', () => {
  const error = new ApiError('API request failed: GET /api/network (502)', 502, null);

  assert.deepEqual(describeNetworkError(error), BACKEND_UNREACHABLE);
  assert.equal(describeNetworkError(error).command, BACKEND_LOG_COMMAND);
});

test('503 BASE_NETWORK_MISSING shows the bootstrap command of the setup screen', () => {
  const error = new ApiError('missing', 503, { code: 'BASE_NETWORK_MISSING', message: 'x' });

  const text = describeNetworkError(error);

  assert.equal(text.title, 'Temel yol ağı bulunamadı');
  assert.equal(text.command, BOOTSTRAP_COMMAND);
});

test('503 BASE_NETWORK_CORRUPT shows the offline rebuild command', () => {
  const error = new ApiError('corrupt', 503, { code: 'BASE_NETWORK_CORRUPT', message: 'x' });

  const text = describeNetworkError(error);

  assert.equal(text.title, 'Temel yol ağı bozuk');
  assert.equal(text.command, REBUILD_COMMAND);
});

test('any other JSON error gives a general message with the HTTP status', () => {
  const error = new ApiError('boom', 500, { code: 'SOMETHING_NEW', message: 'boom' });

  const text = describeNetworkError(error);

  assert.equal(text.title, 'Yol ağı yüklenemedi');
  assert.match(text.detail, /HTTP 500/);
  assert.equal(text.command, BACKEND_LOG_COMMAND);
});

test('the message text never decides the result', () => {
  const error = new ApiError('Base network files are missing', 500, { message: 'missing' });

  assert.equal(describeNetworkError(error).title, 'Yol ağı yüklenemedi');
});

test('the returned object is a copy, so callers cannot change the shared texts', () => {
  const text = describeNetworkError(new ApiError('x'));
  text.title = 'changed';

  assert.equal(BACKEND_UNREACHABLE.title, 'Sunucuya ulaşılamıyor');
});

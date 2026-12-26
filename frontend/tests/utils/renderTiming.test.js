import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  NETWORK_DRAWN_MARK,
  NETWORK_FIRST_DRAW_MEASURE,
  R14_TARGET_MS,
  createNetworkDrawTimer,
} from '../../src/utils/renderTiming.js';

function fakePerformance(startTime) {
  const calls = { mark: [], measure: [] };
  return {
    calls,
    mark: (name) => {
      calls.mark.push(name);
      return { name, startTime };
    },
    measure: (name, options) => calls.measure.push([name, options]),
    now: () => startTime,
  };
}

test('records the first draw once, with the fixed mark and measure names', () => {
  const perf = fakePerformance(812.4);
  const lines = [];
  const markNetworkDrawn = createNetworkDrawTimer({ performance: perf, log: (l) => lines.push(l) });

  const first = markNetworkDrawn();
  const second = markNetworkDrawn();

  assert.deepEqual(first, { ms: 812, withinTarget: true });
  assert.equal(second, first);
  assert.deepEqual(perf.calls.mark, [NETWORK_DRAWN_MARK]);
  assert.deepEqual(perf.calls.measure, [
    [NETWORK_FIRST_DRAW_MEASURE, { start: 0, end: NETWORK_DRAWN_MARK }],
  ]);
  assert.deepEqual(lines, [
    '[R14] network first draw: 812 ms after page start (target <= 3000 ms)',
  ]);
});

test('a draw after the target is reported as outside it', () => {
  const markNetworkDrawn = createNetworkDrawTimer({
    performance: fakePerformance(R14_TARGET_MS + 1),
    log: () => {},
  });

  assert.deepEqual(markNetworkDrawn(), { ms: R14_TARGET_MS + 1, withinTarget: false });
});

test('the logged value does not depend on performance.measure', () => {
  const perf = fakePerformance(100);
  perf.measure = () => {
    throw new Error('not supported');
  };
  const markNetworkDrawn = createNetworkDrawTimer({ performance: perf, log: () => {} });

  assert.deepEqual(markNetworkDrawn(), { ms: 100, withinTarget: true });
});

test('without the performance API nothing is logged', () => {
  const lines = [];
  // null, not undefined: undefined would fall back to the default globalThis.performance
  const markNetworkDrawn = createNetworkDrawTimer({ performance: null, log: (l) => lines.push(l) });

  assert.equal(markNetworkDrawn(), null);
  assert.deepEqual(lines, []);
});

test('the real performance API of the runtime works', () => {
  const markNetworkDrawn = createNetworkDrawTimer({ log: () => {} });
  const result = markNetworkDrawn();

  assert.equal(typeof result.ms, 'number');
  assert.ok(result.ms >= 0);
});

import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  DEFAULT_TIME_WINDOW_ID,
  TIME_WINDOWS,
  getTimeWindow,
} from '../../src/constants/timeWindows.js';

for (const { id, label, shortLabel, timeRange } of TIME_WINDOWS) {
  test(`${id} has a time range that the backend accepts and the labels show`, () => {
    const { start, end } = timeRange;
    assert.match(start, /^([01]\d|2[0-3]):[0-5]\d$/);
    assert.match(end, /^([01]\d|2[0-3]):[0-5]\d$/);
    assert.ok(start < end, `${start} must be before ${end}`);
    assert.ok(label.includes(`${start}–${end}`));
    assert.ok(shortLabel.includes(`${start}–${end}`));
  });
}

test('the default is the morning peak, like in the backend', () => {
  assert.deepEqual(getTimeWindow(DEFAULT_TIME_WINDOW_ID).timeRange, {
    start: '07:00',
    end: '09:00',
  });
});

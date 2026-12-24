// Compares the constants with the tables of docs/api/openapi.md, the API contract.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { ERROR_CODES, JOB_ERROR_CODES } from '../../src/constants/errorCodes.js';

const contract = readFileSync(new URL('../../../docs/api/openapi.md', import.meta.url), 'utf8');

/** Codes in the table that follows `header`; `row` captures the code of a line. */
function codesOfTable(header, row) {
  const start = contract.indexOf(header);
  assert.notEqual(start, -1, `table not found in openapi.md: ${header}`);
  const lines = contract.slice(start).split(/\r?\n/).slice(2); // skip header and separator
  const end = lines.findIndex((line) => !line.startsWith('|'));
  return lines.slice(0, end).map((line) => line.match(row)[1]);
}

function assertSameCodes(constants, codes) {
  assert.deepEqual(Object.values(constants).sort(), [...codes].sort());
  for (const [name, value] of Object.entries(constants)) {
    assert.equal(name, value);
  }
}

test('ERROR_CODES matches the error catalogue of the contract', () => {
  const codes = codesOfTable('| Status | `code` | `failedCheck` |', /^\| \d{3} \| `([A-Z_]+)` \|/);
  assert.equal(codes.length, 17);
  assertSameCodes(ERROR_CODES, codes);
});

test('JOB_ERROR_CODES matches the job error table of the contract', () => {
  const codes = codesOfTable('| Job error code | Meaning |', /^\| `([A-Z_]+)` \|/);
  assert.equal(codes.length, 4);
  assertSameCodes(JOB_ERROR_CODES, codes);
});

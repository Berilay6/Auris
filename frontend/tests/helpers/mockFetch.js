/**
 * Replaces fetch() until the test `t` ends. `respond` returns the Response of
 * every call, or throws to simulate a failed connection.
 *
 * Returns a function that gives the arguments of all calls so far.
 */
export function mockFetch(t, respond) {
  const fetchMock = t.mock.method(globalThis, 'fetch', async () => respond());
  return () => fetchMock.mock.calls.map((call) => call.arguments);
}

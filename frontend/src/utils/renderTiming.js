/**
 * R14 measurement: time from the start of the page load to the first drawing
 * of the road network on the map (target: at most 3 s, SCRUM-33).
 *
 * The time is the `startTime` of a performance mark, which counts from the
 * page's time origin (navigation start). It covers loading the JavaScript, the
 * cold-start check, GET /api/network and drawing the edges. The mark and a
 * measure with the same span are also visible in the DevTools Performance tab.
 */

export const NETWORK_DRAWN_MARK = 'auris:network-drawn';
export const NETWORK_FIRST_DRAW_MEASURE = 'auris:network-first-draw';
export const R14_TARGET_MS = 3000;

/**
 * Returns a function that records the first network drawing once and logs one
 * line; later calls do nothing and return the first result.
 * The result is `{ ms, withinTarget }`, or null when `performance` is missing.
 */
export function createNetworkDrawTimer({
  performance: perf = globalThis.performance,
  log = console.info,
} = {}) {
  let result;

  return function markNetworkDrawn() {
    if (result !== undefined) return result;
    if (typeof perf?.mark !== 'function') {
      result = null;
      return result;
    }

    const mark = perf.mark(NETWORK_DRAWN_MARK);
    const ms = Math.round(mark?.startTime ?? perf.now());
    try {
      perf.measure(NETWORK_FIRST_DRAW_MEASURE, { start: 0, end: NETWORK_DRAWN_MARK });
    } catch {
      // Only for the DevTools timeline; the logged value does not depend on it.
    }

    result = { ms, withinTarget: ms <= R14_TARGET_MS };
    log(`[R14] network first draw: ${ms} ms after page start (target <= ${R14_TARGET_MS} ms)`);
    return result;
  };
}

/** The page-wide timer used by the map. */
export const markNetworkDrawn = createNetworkDrawTimer();

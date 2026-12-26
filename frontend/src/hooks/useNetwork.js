import { useCallback, useEffect, useState } from 'react';
import { loadNetworkLayers } from '../utils/networkLayers.js';

/**
 * Loads the base road network from GET /api/network when the map screen opens
 * (SCRUM-33). The screen is mounted only after the cold-start check in `App`
 * passed, so this hook never calls /api/system/status itself.
 *
 * Returns `{ phase, network, error, retry }`:
 * - `phase` is 'loading' while the request runs, 'ready' when the network
 *   arrived, or 'error' when it could not be loaded.
 * - `network` is `{ edges, nodes }` (drawable lists from utils/networkLayers.js),
 *   or null before the first successful load.
 * - `error` is the `ApiError` of the last failed load, or null. Turn it into
 *   text with `describeNetworkError` (utils/networkLoadError.js).
 * - `retry()` loads the network again. The client never retries by itself.
 */
export default function useNetwork() {
  const [phase, setPhase] = useState('loading');
  const [network, setNetwork] = useState(null);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false;
    setPhase('loading');
    setError(null);

    loadNetworkLayers()
      .then((layers) => {
        if (!ignore) {
          setNetwork(layers);
          setPhase('ready');
        }
      })
      .catch((err) => {
        if (!ignore) {
          console.error('[useNetwork]', err);
          setError(err);
          setPhase('error');
        }
      });

    return () => {
      ignore = true;
    };
  }, [attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  return { phase, network, error, retry };
}

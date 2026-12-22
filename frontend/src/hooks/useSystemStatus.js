import { useCallback, useEffect, useState } from 'react';
import { fetchSystemStatus } from '../api/systemApi.js';

/**
 * Loads GET /api/system/status once when the app opens.
 *
 * Returns `{ phase, status, retry }`:
 * - `phase` is 'checking' while the request runs, 'ready' when the body
 *   arrived, or 'unreachable' when the API did not answer.
 * - `status` is the response body, or null.
 * - `retry()` asks the backend again (used by the setup screen).
 *
 * The status is not polled: the endpoint hashes the base network on every call.
 */
export default function useSystemStatus() {
  const [phase, setPhase] = useState('checking');
  const [status, setStatus] = useState(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false;
    setPhase('checking');

    fetchSystemStatus()
      .then((body) => {
        if (!ignore) {
          setStatus(body);
          setPhase('ready');
        }
      })
      .catch((error) => {
        if (!ignore) {
          console.error(error);
          setStatus(null);
          setPhase('unreachable');
        }
      });

    return () => {
      ignore = true;
    };
  }, [attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  return { phase, status, retry };
}

import { describeNetworkError } from '../../utils/networkLoadError.js';

/**
 * NetworkStatusOverlay – box in the middle of the map while the road network
 * loads, or when it could not be loaded (SCRUM-33).
 *
 * The base map and the side panel stay usable underneath. It shows nothing
 * once the network is ready.
 *
 * @param {object} props
 * @param {'loading'|'ready'|'error'} props.phase `phase` of `useNetwork`
 * @param {object|null} [props.error]  `error` of `useNetwork` (an `ApiError`)
 * @param {() => void} [props.onRetry] `retry` of `useNetwork`
 */
export default function NetworkStatusOverlay({ phase, error = null, onRetry }) {
  if (phase === 'loading') {
    return (
      <div className="network-status" role="status" aria-live="polite">
        <span className="network-status__spinner" aria-hidden="true" />
        Yol ağı yükleniyor…
      </div>
    );
  }

  if (phase !== 'error') return null;

  const { title, detail, command } = describeNetworkError(error);
  return (
    <div className="network-status network-status--error" role="alert">
      <strong className="network-status__title">{title}</strong>
      <p className="network-status__detail">{detail}</p>
      {command && <code className="network-status__command">{command}</code>}
      {onRetry && (
        <button type="button" className="btn-primary network-status__retry" onClick={onRetry}>
          Tekrar dene
        </button>
      )}
    </div>
  );
}

import { STATUS_LABELS, STATUS_VALUE_LABELS } from '../../constants/systemStatus.js';

/**
 * Small corner badge with the backend readiness: API, base network and queue.
 *
 * It does not call the backend. It shows the GET /api/system/status body that
 * App loaded at startup; a body that arrived means the API is up.
 *
 * @param {object} props
 * @param {{ baseNetwork: string, queue: string }} props.systemStatus
 */
export default function SystemStatusBadge({ systemStatus }) {
  const items = [
    { key: 'api', value: 'ok' },
    { key: 'baseNetwork', value: systemStatus.baseNetwork },
    { key: 'queue', value: systemStatus.queue },
  ];
  const allOk = items.every((item) => item.value === 'ok');

  return (
    <div className={`api-status api-status--${allOk ? 'ok' : 'down'}`} role="status">
      {items.map(({ key, value }) => {
        const ok = value === 'ok';
        return (
          <span key={key} className="api-status__item">
            <span
              className={`api-status__dot api-status__dot--${ok ? 'ok' : 'down'}`}
              aria-hidden="true"
            />
            {STATUS_LABELS[key]}
            {/* Name the problem in words, so the state does not rely on color alone */}
            {!ok && `: ${STATUS_VALUE_LABELS[value] ?? value}`}
          </span>
        );
      })}
    </div>
  );
}

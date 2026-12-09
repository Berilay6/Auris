/**
 * EdgeInfoBox – seçili SUMO edge'inin bilgilerini gösteren küçük kutu (SCRUM-21).
 * S2'de InterventionDrawer bu seçimi devralacak.
 */
export default function EdgeInfoBox({ edge, onClose }) {
  if (!edge || edge.type !== 'edge') return null;

  const speedKmh = edge.speedKmh ?? (edge.speed != null ? +(edge.speed * 3.6).toFixed(1) : null);

  return (
    <div className="edge-info-box" role="dialog" aria-label="Seçili yol bilgisi">
      <button type="button" className="edge-info-box__close" onClick={onClose} aria-label="Kapat">
        ×
      </button>
      {edge.name && <strong className="edge-info-box__title">{edge.name}</strong>}
      <dl>
        <dt>edgeId</dt>
        <dd>
          <code>{edge.edgeId}</code>
        </dd>
        <dt>Şerit</dt>
        <dd>{edge.lanes ?? '—'}</dd>
        <dt>Hız limiti</dt>
        <dd>
          {speedKmh != null ? `${speedKmh} km/s` : '—'}
          {edge.speed != null && <span className="edge-info-box__muted"> ({edge.speed} m/s)</span>}
        </dd>
      </dl>
    </div>
  );
}

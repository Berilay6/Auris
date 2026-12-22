import {
  BACKEND_LOG_COMMAND,
  BASE_NETWORK_PROBLEMS,
} from '../constants/systemStatus.js';

/**
 * Full-page screen shown instead of the map when the app must not start:
 * the base network is missing or corrupt (`reason` = 'missing' | 'corrupt'),
 * or the backend API cannot be reached (`reason` = 'unreachable').
 *
 * It only shows what GET /api/system/status reported; it checks nothing itself.
 *
 * @param {object} props
 * @param {'missing'|'corrupt'|'unreachable'} props.reason
 * @param {() => void} props.onRetry Asks the backend for the status again
 */
export default function SetupRequiredScreen({ reason, onRetry }) {
  const isUnreachable = reason === 'unreachable';
  // An unknown server value is treated like a corrupt network: the map stays closed.
  const problem = BASE_NETWORK_PROBLEMS[reason] ?? BASE_NETWORK_PROBLEMS.corrupt;

  return (
    <div className="setup-screen">
      <section className="setup-screen__card" role="alert">
        {!isUnreachable ? (
          <>
            <p className="setup-screen__eyebrow">Kurulum gerekli</p>
            <h1 className="setup-screen__title">{problem.title}</h1>
            <p>{problem.detail}</p>
            <p>
              Harita, temel yol ağı hazır olmadan açılmaz. <code>backend/</code> klasöründe şu
              komutu çalıştırın:
            </p>
            <pre className="setup-screen__command">
              <code>{problem.command}</code>
            </pre>
          </>
        ) : (
          <>
            <p className="setup-screen__eyebrow">Bağlantı yok</p>
            <h1 className="setup-screen__title">Sunucuya ulaşılamıyor</h1>
            <p>
              Arayüz backend API&apos;sine bağlanamadı, bu yüzden sistemin hazır olup olmadığı
              denetlenemedi. Servislerin çalıştığından emin olun.
            </p>
          </>
        )}

        <p className="setup-screen__hint">
          Ayrıntı için: <code>{BACKEND_LOG_COMMAND}</code>
        </p>

        <button type="button" className="btn-primary" onClick={onRetry}>
          Tekrar dene
        </button>
      </section>
    </div>
  );
}

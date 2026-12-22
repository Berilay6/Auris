import 'leaflet/dist/leaflet.css';
import MapDashboardScreen from './screens/MapDashboardScreen.jsx';
import SetupRequiredScreen from './screens/SetupRequiredScreen.jsx';
import useSystemStatus from './hooks/useSystemStatus.js';

/**
 * Application root. Global context providers (for example the S2 scenario
 * cart, ScenarioCartProvider) will wrap the screens here.
 *
 * Cold start gate: the map opens only when GET /api/system/status reports a
 * usable base network. Otherwise the setup screen is shown and the map (and its
 * data files) is never loaded.
 */
export default function App() {
  const { phase, status, retry } = useSystemStatus();

  if (phase === 'checking') {
    return (
      <div className="setup-screen">
        <p className="setup-screen__checking" role="status">
          Sistem denetleniyor…
        </p>
      </div>
    );
  }

  if (phase === 'unreachable') {
    return <SetupRequiredScreen reason="unreachable" onRetry={retry} />;
  }

  if (status.baseNetwork !== 'ok') {
    return <SetupRequiredScreen reason={status.baseNetwork} onRetry={retry} />;
  }

  return <MapDashboardScreen systemStatus={status} />;
}

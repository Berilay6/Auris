import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import NetworkMap from '../components/map/NetworkMap.jsx';
import NetworkStatusOverlay from '../components/map/NetworkStatusOverlay.jsx';
import SystemStatusBadge from '../components/common/SystemStatusBadge.jsx';
import DemandWarningBanner from '../components/common/DemandWarningBanner.jsx';
import DataSourcesPopover from '../components/common/DataSourcesPopover.jsx';
import KpiCards from '../components/panels/KpiCards.jsx';
import TimeRangePicker from '../components/panels/TimeRangePicker.jsx';
import { PILOT_REGION } from '../constants/mapConfig.js';
import { DEFAULT_TIME_WINDOW_ID, getTimeWindow } from '../constants/timeWindows.js';
import useNetwork from '../hooks/useNetwork.js';
import { parseOsmXml } from '../utils/osmParser.js';

const OSM_DATA_URL = '/data/midtown_east.osm';

async function loadOsmNetwork(signal) {
  const response = await fetch(OSM_DATA_URL, { signal });
  if (!response.ok) {
    throw new Error(`${OSM_DATA_URL} yüklenemedi (HTTP ${response.status})`);
  }
  const xmlText = await response.text();
  return parseOsmXml(xmlText);
}

// Placeholder KPI cards until simulation results are available.
const PLACEHOLDER_KPIS = [
  { key: 'totalVehicles', label: 'Toplam Araç', value: '1,284' },
  { key: 'avgSpeed', label: 'Ort. Hız', value: '23 km/s' },
  { key: 'networkLength', label: 'Ağ Uzunluğu', value: '6.4 km' },
];

/**
 * S1 map dashboard: the map (left 80%) and the decision support panel (right 20%).
 * The map draws the offline midtown_east.osm base map and, on top of it, the
 * SUMO base network loaded from GET /api/network (`useNetwork`, SCRUM-33).
 * App mounts this screen only after the cold-start check passed.
 *
 * @param {object} props
 * @param {object} props.systemStatus GET /api/system/status body loaded by App
 */
export default function MapDashboardScreen({ systemStatus }) {
  const mapRef = useRef(null);

  const [selectedTimeWindow, setSelectedTimeWindow] = useState(DEFAULT_TIME_WINDOW_ID);
  const [activeScenario] = useState({ id: 'base', name: 'Base Scenario' });
  const [kpis, setKpis] = useState(PLACEHOLDER_KPIS); // eslint-disable-line no-unused-vars

  const { phase: networkPhase, network: sumoNetwork, error: networkError, retry: retryNetwork } =
    useNetwork();

  const [osmNetwork, setOsmNetwork] = useState(null);
  const [isRegionLoading, setIsRegionLoading] = useState(true);
  const [selectedElement, setSelectedElement] = useState(null);

  // Load and parse public/data/midtown_east.osm when the screen opens
  useEffect(() => {
    const controller = new AbortController();
    setIsRegionLoading(true);
    loadOsmNetwork(controller.signal)
      .then((parsed) => {
        setOsmNetwork(parsed);
      })
      .catch((err) => {
        if (err.name !== 'AbortError') {
          console.error('[MapDashboardScreen] OSM verisi yüklenemedi:', err);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsRegionLoading(false);
        }
      });
    return () => controller.abort();
  }, []);

  // Simulation state, used later by the S3 modals, the heat map and the S5 pins
  // simulationStatus: 'idle' | 'running' | 'succeeded' | 'failed'
  const [simulationStatus] = useState('idle'); // eslint-disable-line no-unused-vars
  const [results] = useState(null); // eslint-disable-line no-unused-vars

  const timeWindow = useMemo(() => getTimeWindow(selectedTimeWindow), [selectedTimeWindow]);

  const handleElementSelect = useCallback((element) => {
    setSelectedElement(element);
    // S2: selecting an element will open the InterventionDrawer (isDrawerOpen = !!selectedElement)
  }, []);

  const handleLoadRegion = useCallback(async () => {
    setIsRegionLoading(true);
    try {
      if (!osmNetwork) {
        const parsed = await loadOsmNetwork();
        setOsmNetwork(parsed);
      }
      if (mapRef.current && PILOT_REGION.boundary?.length) {
        mapRef.current.fitBounds(PILOT_REGION.boundary, { padding: [36, 36] });
      }
    } catch (err) {
      console.error('[MapDashboardScreen] OSM verisi yüklenemedi:', err);
    } finally {
      setIsRegionLoading(false);
    }
  }, [osmNetwork]);

  return (
    <div className="dashboard">
      <main className="dashboard__map">
        <NetworkMap
          osmNetwork={osmNetwork}
          sumoNetwork={sumoNetwork}
          selectedElement={selectedElement}
          onElementSelect={handleElementSelect}
          onMapReady={(mapInstance) => {
            mapRef.current = mapInstance;
          }}
        >
          {/* Future layers: <CongestionLayer />, <AlertMarker /> */}
        </NetworkMap>
        <NetworkStatusOverlay phase={networkPhase} error={networkError} onRetry={retryNetwork} />
        <DemandWarningBanner demand={systemStatus.demand} />
        <SystemStatusBadge systemStatus={systemStatus} />
      </main>

      <aside className="dashboard__sidebar">
        <header className="sidebar__header">
          <h1>TOBB ETÜ</h1>
          <h2>Karar Destek Paneli</h2>
        </header>

        <hr className="sidebar__divider" />

        <section className="scenario-info">
          <p className="sidebar__section-label">Aktif Senaryo:</p>
          <p className="scenario-info__name">{activeScenario.name}</p>
          <p className="scenario-info__window">{timeWindow.shortLabel}</p>
        </section>

        <KpiCards items={kpis} />

        <section className="sidebar__controls">
          <TimeRangePicker
            value={selectedTimeWindow}
            onChange={setSelectedTimeWindow}
            disabled={isRegionLoading}
          />
          <button
            type="button"
            className="btn-primary"
            onClick={handleLoadRegion}
            disabled={isRegionLoading}
          >
            {isRegionLoading ? 'Yükleniyor…' : 'Bölgeyi Yükle'}
          </button>
        </section>

        <DataSourcesPopover />
      </aside>

      {/* Future overlays: S2 InterventionDrawer, S3 SimulationProgressModal, S3b ValidationErrorModal */}
    </div>
  );
}

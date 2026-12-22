// Display texts for the values of GET /api/system/status.
// These only map server values to labels; the client never decides readiness itself.

// Same value as DEFAULT_DEMAND_WINDOW in backend/auris/orchestration/system_status.py.
export const DEFAULT_DEMAND_WINDOW = '07:00-09:00';

// Same commands as the `suggestion` of the 503 errors of GET /api/network.
// Missing: download OSM and build the base network (needs internet).
export const BOOTSTRAP_COMMAND = 'python -m auris.cli.bootstrap_network';
// Corrupt: rebuild offline from the local midtown_east.osm; the same snapshot
// gives the same network, so edge ids and saved scenarios stay valid.
export const REBUILD_COMMAND = 'python -m auris.cli.build_base_network --force';

export const BACKEND_LOG_COMMAND = 'docker compose logs auris-backend';

// What the setup screen shows for each base network state that blocks the map.
export const BASE_NETWORK_PROBLEMS = {
  missing: {
    title: 'Temel yol ağı bulunamadı',
    detail:
      'auris-data/base_network/ klasöründe base.net.xml ve manifest.json dosyaları olmalı.',
    command: BOOTSTRAP_COMMAND,
  },
  corrupt: {
    title: 'Temel yol ağı bozuk',
    detail:
      'base.net.xml, manifest.json içindeki SHA-256 parmak iziyle uyuşmuyor ya da manifest.json okunamıyor.',
    command: REBUILD_COMMAND,
  },
};

export const DEMAND_MISSING_MESSAGE =
  'Simülasyon için önce talep hazırlama adımı çalıştırılmalı.';

// Labels for the corner status badge.
export const STATUS_LABELS = {
  api: 'API',
  baseNetwork: 'Temel ağ',
  queue: 'Kuyruk',
};

export const STATUS_VALUE_LABELS = {
  ok: 'ok',
  missing: 'eksik',
  corrupt: 'bozuk',
  down: 'kapalı',
};

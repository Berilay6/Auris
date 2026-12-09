import { useEffect, useMemo, useState } from 'react';
import L from 'leaflet';
import { Polyline, useMap, useMapEvents } from 'react-leaflet';

const EDGE_STYLE = { color: '#0f766e', weight: 4, opacity: 0.85 };
const HOVER_STYLE = { color: '#f59e0b', weight: 7, opacity: 1 };
const SELECTED_STYLE = { color: '#2563eb', weight: 7, opacity: 1 };

/** GeoJSON [lon, lat] → Leaflet [lat, lon] */
function toLatLngs(geometry) {
  if (!geometry) return [];
  if (geometry.type === 'LineString') return geometry.coordinates.map(([lon, lat]) => [lat, lon]);
  if (geometry.type === 'MultiLineString') {
    return geometry.coordinates.map((line) => line.map(([lon, lat]) => [lat, lon]));
  }
  return [];
}

/**
 * GeoJSON FeatureCollection'ı Leaflet'in çizebileceği edge listesine çevirir.
 * Saf fonksiyon: test edilebilir, bileşen dışında da kullanılabilir.
 */
export function featuresToEdges(geojson) {
  return (geojson?.features ?? [])
    .map((f) => ({
      id: String(f.properties?.edgeId ?? f.id),
      type: 'edge',
      ...f.properties,
      edgeId: String(f.properties?.edgeId ?? f.id),
      positions: toLatLngs(f.geometry),
    }))
    .filter((e) => e.positions.length > 0);
}

/**
 * SumoNetworkLayer – SUMO `base.net.xml`'den üretilen `network.geojson`
 * edge'lerini çizer (SCRUM-21 / AS1).
 *  - Üzerine gelince vurgular
 *  - Tıklayınca edge'i seçer (bilgi kutusu NetworkMap'te gösterilir)
 *  - Yüklenince haritayı ağın sınırlarına yakınlaştırır
 *
 * @param {object}   props
 * @param {string}   [props.url]               GeoJSON adresi (varsayılan: /network.geojson)
 * @param {object|null} [props.selectedElement] Seçili eleman ({ id, type, ... })
 * @param {(el: object|null) => void} [props.onElementSelect]
 * @param {boolean}  [props.fitOnLoad]         Yüklenince ağ sınırlarına yakınlaş
 */
export default function SumoNetworkLayer({
  url = '/network.geojson',
  selectedElement = null,
  onElementSelect,
  fitOnLoad = true,
}) {
  const map = useMap();
  const [edges, setEdges] = useState([]);
  const [hoveredId, setHoveredId] = useState(null);
  const [zoom, setZoom] = useState(() => map.getZoom() || 16);

  useMapEvents({ zoomend: () => setZoom(map.getZoom()) });

  useEffect(() => {
    let cancelled = false;
    fetch(url)
      .then((res) => {
        if (!res.ok) throw new Error(`${url} yüklenemedi (HTTP ${res.status})`);
        return res.json();
      })
      .then((geojson) => {
        if (cancelled) return;
        const parsed = featuresToEdges(geojson);
        setEdges(parsed);
        if (fitOnLoad && parsed.length) {
          const bounds = L.latLngBounds(parsed.flatMap((e) => e.positions.flat(1)));
          if (bounds.isValid()) map.fitBounds(bounds, { padding: [36, 36] });
        }
      })
      .catch((err) => console.error('[SumoNetworkLayer]', err));
    return () => {
      cancelled = true;
    };
  }, [url, fitOnLoad, map]);

  // Zoom arttıkça çizgiler kalınlaşsın
  const scale = useMemo(() => Math.pow(1.25, Math.max(14, Math.min(19, zoom)) - 16), [zoom]);

  return edges.map((edge) => {
    const isSelected = selectedElement?.type === 'edge' && selectedElement?.id === edge.id;
    const isHovered = hoveredId === edge.id;
    const base = isSelected ? SELECTED_STYLE : isHovered ? HOVER_STYLE : EDGE_STYLE;

    return (
      <Polyline
        key={edge.id}
        positions={edge.positions}
        pathOptions={{ ...base, weight: base.weight * scale, lineCap: 'round', lineJoin: 'round' }}
        eventHandlers={{
          mouseover: (e) => {
            setHoveredId(edge.id);
            e.target.bringToFront();
          },
          mouseout: () => setHoveredId((id) => (id === edge.id ? null : id)),
          click: (e) => {
            L.DomEvent.stopPropagation(e);
            onElementSelect?.(edge);
          },
        }}
      />
    );
  });
}

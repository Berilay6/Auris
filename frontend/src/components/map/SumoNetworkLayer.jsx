import { useEffect, useMemo, useState } from 'react';
import L from 'leaflet';
import { Polyline, useMap, useMapEvents } from 'react-leaflet';
import { markNetworkDrawn } from '../../utils/renderTiming.js';

const EDGE_STYLE = { color: '#0f766e', weight: 4, opacity: 0.85 };
const HOVER_STYLE = { color: '#f59e0b', weight: 7, opacity: 1 };
const SELECTED_STYLE = { color: '#2563eb', weight: 7, opacity: 1 };

const NO_EDGES = [];

/**
 * SumoNetworkLayer – draws the SUMO edges of GET /api/network (SCRUM-21, SCRUM-33 / AS1).
 * It loads nothing itself; the screen loads the network with `useNetwork`.
 *  - Highlights the edge under the pointer
 *  - Selects an edge on click (NetworkMap shows the info box)
 *  - Fits the map to the network bounds when the edges arrive
 *  - Records the R14 first-draw time once (utils/renderTiming.js)
 *
 * @param {object}   props
 * @param {Array<object>} [props.edges]        Drawable edges (`featuresToEdges`, utils/networkLayers.js)
 * @param {object|null} [props.selectedElement] Selected element ({ id, type, ... })
 * @param {(el: object|null) => void} [props.onElementSelect]
 * @param {boolean}  [props.fitOnLoad]         Fit the map to the network when the edges arrive
 */
export default function SumoNetworkLayer({
  edges = NO_EDGES,
  selectedElement = null,
  onElementSelect,
  fitOnLoad = true,
}) {
  const map = useMap();
  const [hoveredId, setHoveredId] = useState(null);
  const [zoom, setZoom] = useState(() => map.getZoom() || 16);

  useMapEvents({ zoomend: () => setZoom(map.getZoom()) });

  // Runs after the polylines were added to the map; the next frame is the first paint.
  useEffect(() => {
    if (!edges.length) return undefined;
    if (fitOnLoad) {
      const bounds = L.latLngBounds(edges.flatMap((e) => e.positions.flat(1)));
      if (bounds.isValid()) map.fitBounds(bounds, { padding: [36, 36] });
    }
    const frame = requestAnimationFrame(() => markNetworkDrawn());
    return () => cancelAnimationFrame(frame);
  }, [edges, fitOnLoad, map]);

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

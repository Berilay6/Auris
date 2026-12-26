import { useEffect } from 'react';
import { MapContainer, Pane, Polygon, ZoomControl, useMap, useMapEvents } from 'react-leaflet';
import { MAP_ATTRIBUTION, PILOT_BOUNDARY_STYLE, PILOT_REGION } from '../../constants/mapConfig.js';
import OsmNetworkLayer from './OsmNetworkLayer.jsx';
import PilotBoundaryLayer from './PilotBoundaryLayer.jsx';
import SumoNetworkLayer from './SumoNetworkLayer.jsx';
import JunctionLayer from './JunctionLayer.jsx';
import EdgeInfoBox from './EdgeInfoBox.jsx';

// Above Leaflet's overlayPane (400, OSM base map) and below markerPane (600, labels
// and signals), so the SUMO edges stay visible whichever data file loads first.
const SUMO_PANE_STYLE = { zIndex: 450 };
// Junction dots sit just above the edges, so a highlighted edge (bringToFront) never hides them.
const JUNCTION_PANE_STYLE = { zIndex: 460 };

function MapAttributionAndClickClear({ onElementSelect }) {
  const map = useMap();

  useEffect(() => {
    map.attributionControl?.setPrefix('Leaflet');
    map.attributionControl?.addAttribution(MAP_ATTRIBUTION);
    return () => {
      map.attributionControl?.removeAttribution(MAP_ATTRIBUTION);
    };
  }, [map]);

  useMapEvents({
    click: () => onElementSelect?.(null),
  });

  return null;
}

/**
 * NetworkMap – interactive map (left area of S1): the offline `midtown_east.osm`
 * base map, and the SUMO base network of GET /api/network on top of it.
 *
 * Presentation only; it computes nothing. Future layers are passed as
 * `children` into the MapContainer:
 *   - heat map           -> <CongestionLayer results />
 *   - S5 bottleneck pins -> <AlertMarker alerts />
 *
 * @param {object}   props
 * @param {Array<[number, number]>} [props.boundary] Pilot region polygon
 * @param {[number, number]} [props.center]   Fallback map centre
 * @param {number}   [props.zoom]             Fallback zoom level
 * @param {boolean}  [props.showBoundary]     Draw the pilot region boundary
 * @param {string}   [props.overlayLabel]     Top-left info label
 * @param {object|null} [props.osmNetwork]    Parsed `midtown_east.osm` base map
 * @param {{edges: object[], nodes: object[]}|null} [props.sumoNetwork] Base network from `useNetwork`
 * @param {object|null} [props.selectedElement] Selected edge/node ({ id, type, ... })
 * @param {(el: object|null) => void} [props.onElementSelect] Selection callback
 * @param {(map: L.Map) => void} [props.onMapReady] Access to the Leaflet map instance
 * @param {React.ReactNode} [props.children]  Extra map layers
 */
export default function NetworkMap({
  boundary = PILOT_REGION.boundary,
  center = PILOT_REGION.center,
  zoom = PILOT_REGION.zoom,
  showBoundary = true,
  overlayLabel = PILOT_REGION.label,
  osmNetwork = null,
  sumoNetwork = null,
  selectedElement = null,
  onElementSelect,
  onMapReady,
  children,
}) {
  const viewProps = boundary?.length
    ? { bounds: boundary, boundsOptions: { padding: [36, 36] } }
    : { center, zoom };

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      <MapContainer
        {...viewProps}
        minZoom={14}
        maxZoom={19}
        zoomControl={false}
        scrollWheelZoom
        dragging
        style={{ width: '100%', height: '100%' }}
        ref={onMapReady}
      >
        <MapAttributionAndClickClear onElementSelect={onElementSelect} />
        <ZoomControl position="bottomleft" />

        {/* 1. Pilot region block fill (under the roads) */}
        {showBoundary && <PilotBoundaryLayer boundary={boundary} />}

        {/* 2. OSM base layer: roads, one-way arrows, street names, traffic lights.
               Not selectable; selection comes from the SUMO layer. */}
        <OsmNetworkLayer
          network={osmNetwork}
          selectedElement={selectedElement}
          onElementSelect={onElementSelect}
          interactive={false}
        />

        {/* 2b. SUMO edge layer (GET /api/network): hover highlight and edge selection */}
        <Pane name="sumo-network" style={SUMO_PANE_STYLE}>
          <SumoNetworkLayer
            edges={sumoNetwork?.edges}
            selectedElement={selectedElement}
            onElementSelect={onElementSelect}
          />
        </Pane>

        {/* 2c. SUMO junctions (GET /api/network): small dots, display only */}
        <Pane name="sumo-junctions" style={JUNCTION_PANE_STYLE}>
          <JunctionLayer nodes={sumoNetwork?.nodes} />
        </Pane>

        {/* 3. Dashed pilot boundary, drawn above the roads so it stays visible */}
        {showBoundary && boundary?.length > 0 && (
          <Polygon positions={boundary} pathOptions={PILOT_BOUNDARY_STYLE} interactive={false} />
        )}

        {children}
      </MapContainer>

      {overlayLabel && <div className="map-overlay-label">{overlayLabel}</div>}
      <EdgeInfoBox edge={selectedElement} onClose={() => onElementSelect?.(null)} />
    </div>
  );
}

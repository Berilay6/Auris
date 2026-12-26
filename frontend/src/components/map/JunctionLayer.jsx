import { CircleMarker } from 'react-leaflet';

// Small dots: visible at the pilot zoom levels without hiding the edges.
export const JUNCTION_STYLE = {
  radius: 3,
  color: '#0f1f3d',
  weight: 1,
  fillColor: '#ffffff',
  fillOpacity: 1,
};

const NO_NODES = [];

/**
 * JunctionLayer – draws the junctions (`nodes`) of GET /api/network as small
 * dots (SCRUM-33 / AS1).
 *
 * Display only: the dots are not interactive, so a click goes through to the
 * edge or the map below. Junction selection belongs to SCRUM-36.
 *
 * @param {object} props
 * @param {Array<object>} [props.nodes] Drawable junctions (`featuresToNodes`, utils/networkLayers.js)
 */
export default function JunctionLayer({ nodes = NO_NODES }) {
  return nodes.map((node) => (
    <CircleMarker
      key={node.id}
      center={node.position}
      pathOptions={JUNCTION_STYLE}
      interactive={false}
    />
  ));
}

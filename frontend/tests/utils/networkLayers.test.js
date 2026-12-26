import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ERROR_CODES } from '../../src/constants/errorCodes.js';
import {
  featuresToEdges,
  featuresToNodes,
  loadNetworkLayers,
} from '../../src/utils/networkLayers.js';
import { mockFetch } from '../helpers/mockFetch.js';

// Shapes as served by GET /api/network (backend/auris/network/geojson_exporter.py)
const edgeFeature = {
  type: 'Feature',
  id: '1498928837#0',
  geometry: {
    type: 'LineString',
    coordinates: [
      [-73.9701, 40.7597],
      [-73.9695, 40.7601],
    ],
  },
  properties: {
    edgeId: '1498928837#0',
    fromNode: '42432847',
    toNode: '42432856',
    lanes: 1,
    laneCount: 1,
    speed: 11.18,
    speedKmh: 40.2,
    speedLimit: 40.2,
    length: 79.3,
    name: 'East 55th Street',
    highway: 'highway.residential',
  },
};

const nodeFeature = {
  type: 'Feature',
  id: '42432847',
  geometry: { type: 'Point', coordinates: [-73.9701, 40.7597] },
  properties: {
    nodeId: '42432847',
    junctionType: 'TRAFFIC_LIGHT',
    incomingEdges: ['a'],
    outgoingEdges: ['1498928837#0'],
  },
};

const collection = (...features) => ({ type: 'FeatureCollection', features });

test('featuresToEdges keeps the properties and swaps [lon, lat] to [lat, lon]', () => {
  const [edge] = featuresToEdges(collection(edgeFeature));

  assert.equal(edge.id, '1498928837#0');
  assert.equal(edge.type, 'edge');
  assert.equal(edge.edgeId, '1498928837#0');
  assert.equal(edge.lanes, 1);
  assert.equal(edge.speedKmh, 40.2);
  assert.equal(edge.name, 'East 55th Street');
  assert.deepEqual(edge.positions, [
    [40.7597, -73.9701],
    [40.7601, -73.9695],
  ]);
});

test('featuresToEdges uses the feature id when edgeId is missing and always returns strings', () => {
  const feature = { ...edgeFeature, id: 7, properties: { lanes: 2 } };
  const [edge] = featuresToEdges(collection(feature));

  assert.equal(edge.id, '7');
  assert.equal(edge.edgeId, '7');
});

test('featuresToEdges supports MultiLineString and drops edges without a line', () => {
  const multi = {
    ...edgeFeature,
    id: 'm',
    properties: { edgeId: 'm' },
    geometry: {
      type: 'MultiLineString',
      coordinates: [[[1, 2], [3, 4]], [[5, 6], [7, 8]]],
    },
  };
  const point = { ...edgeFeature, id: 'p', properties: { edgeId: 'p' }, geometry: nodeFeature.geometry };
  const none = { ...edgeFeature, id: 'n', properties: { edgeId: 'n' }, geometry: null };

  const edges = featuresToEdges(collection(multi, point, none));

  assert.deepEqual(edges.map((e) => e.id), ['m']);
  assert.deepEqual(edges[0].positions, [[[2, 1], [4, 3]], [[6, 5], [8, 7]]]);
});

test('featuresToEdges and featuresToNodes accept a missing collection', () => {
  assert.deepEqual(featuresToEdges(undefined), []);
  assert.deepEqual(featuresToNodes(null), []);
});

test('featuresToNodes returns junction points as [lat, lon]', () => {
  const [node] = featuresToNodes(collection(nodeFeature));

  assert.equal(node.id, '42432847');
  assert.equal(node.type, 'node');
  assert.equal(node.nodeId, '42432847');
  assert.equal(node.junctionType, 'TRAFFIC_LIGHT');
  assert.deepEqual(node.position, [40.7597, -73.9701]);
});

test('featuresToNodes drops features that are not points', () => {
  const notPoint = { ...nodeFeature, id: 'x', geometry: edgeFeature.geometry };
  assert.deepEqual(featuresToNodes(collection(notPoint)), []);
});

test('loadNetworkLayers reads /api/network and returns drawable edges and nodes', async (t) => {
  const calls = mockFetch(t, () =>
    Response.json({ edges: collection(edgeFeature), nodes: collection(nodeFeature) }),
  );

  const layers = await loadNetworkLayers();

  assert.deepEqual(calls(), [['/api/network', { method: 'GET' }]]);
  assert.deepEqual(layers.edges.map((e) => e.id), ['1498928837#0']);
  assert.deepEqual(layers.nodes.map((n) => n.id), ['42432847']);
});

test('loadNetworkLayers passes on the ApiError of a corrupt base network', async (t) => {
  const body = {
    code: 'BASE_NETWORK_CORRUPT',
    message: 'Base network integrity check failed against manifest.json.',
    suggestion: 'Run `python -m auris.cli.build_base_network --force`.',
  };
  mockFetch(t, () => Response.json(body, { status: 503 }));

  await assert.rejects(loadNetworkLayers(), {
    name: 'ApiError',
    status: 503,
    code: ERROR_CODES.BASE_NETWORK_CORRUPT,
    body,
  });
});

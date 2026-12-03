// Map sources, layers and the data that feeds them.
import { NO_DATA_COLOR, RISKS } from './utils.js'

const riskColors = RISKS.flatMap(({ color }, level) => [level, color])
const collection = (features) => ({ type: 'FeatureCollection', features })
const ifSelected = (yes, no) => ['case', ['get', 'selected'], yes, no]

export const EMPTY = collection([])

export const routeData = (routes, selectedId) =>
  collection(
    routes.flatMap((route) =>
      route.segments.map((segment) => ({
        type: 'Feature',
        geometry: { type: 'LineString', coordinates: segment.coordinates },
        properties: { routeId: route.id, risk: segment.risk, selected: route.id === selectedId },
      })),
    ),
  )

export const checkpointData = (routes, selectedId) =>
  collection(
    routes.flatMap((route) =>
      route.checkpoints.map((point, index) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [point.lng, point.lat] },
        properties: { routeId: route.id, index, risk: point.risk, selected: route.id === selectedId },
      })),
    ),
  )

// Each grid cell stores its risk for every hour as h0, h1, ... h48.
export const heatPaint = (hour) => ({
  'fill-color': ['match', ['get', `h${hour}`], ...riskColors, NO_DATA_COLOR],
  'fill-antialias': false,
  'fill-opacity': ['match', ['get', `h${hour}`], 0, 0.14, -1, 0.2, 0.45],
})

export function addLayers(map) {
  for (const id of ['heat', 'routes', 'checkpoints']) {
    map.addSource(id, { type: 'geojson', data: EMPTY })
  }
  map.addLayer({ id: 'heat', type: 'fill', source: 'heat', paint: heatPaint(0) })

  const layout = {
    'line-cap': 'round',
    'line-join': 'round',
    'line-sort-key': ifSelected(1, 0),
  }
  map.addLayer({
    id: 'route-casing',
    type: 'line',
    source: 'routes',
    layout,
    paint: { 'line-color': ifSelected('#1b2733', '#ffffff'), 'line-width': ifSelected(10, 6) },
  })
  map.addLayer({
    id: 'route-lines',
    type: 'line',
    source: 'routes',
    layout,
    paint: {
      'line-color': ['match', ['get', 'risk'], ...riskColors, NO_DATA_COLOR],
      'line-width': ifSelected(6, 3.5),
      'line-opacity': ifSelected(1, 0.7),
    },
  })
  map.addLayer({
    id: 'checkpoints',
    type: 'circle',
    source: 'checkpoints',
    layout: { 'circle-sort-key': ifSelected(1, 0) },
    paint: {
      'circle-color': ['match', ['get', 'risk'], ...riskColors, NO_DATA_COLOR],
      'circle-radius': ifSelected(5, 3),
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': ifSelected(2, 1),
    },
  })
}

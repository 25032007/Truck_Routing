import { LngLatBounds, Map, Marker, NavigationControl, Popup, setWorkerUrl } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef, useState } from 'react'
import { addLayers, checkpointData, EMPTY, heatPaint, routeData } from '../mapLayers.js'
import { formatDuration, formatTime, NO_DATA_COLOR, RISKS, routeName } from '../utils.js'
import HeatmapControl from './HeatmapControl.jsx'

setWorkerUrl(workerUrl)

const MAP_STYLE = 'https://tiles.openfreemap.org/styles/positron'
// Route labels sit at different points so they do not cover each other.
const LABEL_POSITIONS = [0.5, 0.3, 0.7]

function popupHtml(point) {
  const risk = RISKS[point.risk]
  const textColor = point.risk === 1 || point.risk === 2 ? '#0f172a' : '#fff'
  return `<div class="popup-card">
    <div class="popup-head">
      <strong class="mono">Mile ${Math.round(point.mile)}</strong>
      <span class="popup-chip" style="background:${risk.color};color:${textColor}">${risk.label}</span>
    </div>
    <div class="popup-eta">${formatTime(point.eta)}</div>
    <div class="popup-grid mono">
      <span>Wind</span><b>${Math.round(point.wind_mph)} mph</b>
      <span>Rain</span><b>${point.rain_in_hr.toFixed(2)} in/hr</b>
      <span>Snow</span><b>${point.snow_in_hr.toFixed(2)} in/hr</b>
    </div>
  </div>`
}

function routeLabel(route, selected, onSelect) {
  const button = document.createElement('button')
  button.className = selected ? 'route-label selected' : 'route-label'
  button.innerHTML = `<strong>${routeName(route.id)}</strong>
    ${formatDuration(route.duration_hours)}, ${Math.round(route.distance_miles)} mi`
  button.onclick = () => onSelect(route.id)
  return button
}

export default function MapView({ plan, selectedId, view, onSelect, heatmap, onRetryHeatmap }) {
  const container = useRef(null)
  const [map, setMap] = useState(null)
  const [heat, setHeat] = useState({ hour: 0, visible: true })

  // Create the map once. onSelect never changes, so it is safe to use here.
  useEffect(() => {
    const instance = new Map({ container: container.current, style: MAP_STYLE, center: [-97, 39], zoom: 3.4 })
    instance.addControl(new NavigationControl({ showCompass: false }))
    instance.on('load', () => {
      addLayers(instance)
      setMap(instance)
    })
    instance.on('click', 'checkpoints', (event) => {
      const { routeId, index } = event.features[0].properties
      onSelect(routeId, index)
    })
    instance.on('click', 'route-lines', (event) => {
      const onCheckpoint = instance.queryRenderedFeatures(event.point, { layers: ['checkpoints'] })
      if (!onCheckpoint.length) onSelect(event.features[0].properties.routeId)
    })
    for (const layer of ['checkpoints', 'route-lines']) {
      instance.on('mouseenter', layer, () => (instance.getCanvas().style.cursor = 'pointer'))
      instance.on('mouseleave', layer, () => (instance.getCanvas().style.cursor = ''))
    }
    return () => {
      setMap(null)
      instance.remove()
    }
  }, [onSelect])

  // Zoom to the trip whenever a new plan arrives.
  useEffect(() => {
    if (!map || !plan) return
    const bounds = new LngLatBounds()
    plan.routes.forEach((r) => r.segments.forEach((s) => s.coordinates.forEach((c) => bounds.extend(c))))
    map.fitBounds(bounds, { padding: { top: 100, bottom: 160, left: 50, right: 50 } })
  }, [map, plan])

  useEffect(() => {
    if (!map) return
    const routes = plan?.routes ?? []
    map.getSource('routes').setData(routeData(routes, selectedId))
    map.getSource('checkpoints').setData(checkpointData(routes, selectedId))
    if (!plan) return

    const markers = [plan.origin, plan.destination].map((place, i) =>
      new Marker({ color: i ? '#12518a' : '#1b2733' }).setLngLat([place.lng, place.lat]).addTo(map),
    )
    routes.forEach((route) => {
      const number = Number(route.id.split('-')[1]) - 1
      const point = route.checkpoints[Math.floor(route.checkpoints.length * LABEL_POSITIONS[number])]
      const element = routeLabel(route, route.id === selectedId, onSelect)
      markers.push(new Marker({ element }).setLngLat([point.lng, point.lat]).addTo(map))
    })
    return () => markers.forEach((marker) => marker.remove())
  }, [map, plan, selectedId, onSelect])

  // `view` changes on every click, so a closed popup can be opened again.
  useEffect(() => {
    const point = plan?.routes.find((r) => r.id === selectedId)?.checkpoints[view.checkpoint]
    if (!map || !point) return
    const popup = new Popup({ offset: 10 })
      .setLngLat([point.lng, point.lat])
      .setHTML(popupHtml(point))
      .addTo(map)
    if (!map.getBounds().contains([point.lng, point.lat])) map.easeTo({ center: [point.lng, point.lat] })
    return () => popup.remove()
  }, [map, plan, selectedId, view])

  useEffect(() => {
    map?.getSource('heat').setData(heatmap.data?.grid ?? EMPTY)
  }, [map, heatmap.data])

  // Moving the slider only restyles the grid, so it stays smooth.
  useEffect(() => {
    if (!map) return
    Object.entries(heatPaint(heat.hour)).forEach(([name, value]) => map.setPaintProperty('heat', name, value))
    map.setLayoutProperty('heat', 'visibility', heat.visible ? 'visible' : 'none')
  }, [map, heat])

  return (
    <main className="map-area">
      <div ref={container} className="map" />
      <ul className="legend" aria-label="Risk levels">
        {[...RISKS, { label: 'No data', color: NO_DATA_COLOR }].map(({ label, color }) => (
          <li key={label}>
            <i style={{ background: color }} />
            {label}
          </li>
        ))}
      </ul>
      <HeatmapControl
        heatmap={heatmap}
        {...heat}
        onChange={(change) => setHeat({ ...heat, ...change })}
        onRetry={onRetryHeatmap}
      />
    </main>
  )
}

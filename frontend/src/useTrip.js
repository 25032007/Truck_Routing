import { useRef, useState } from 'react'
import { post } from './api.js'

const IDLE = { status: 'idle' }

// The heatmap only needs the rough shape of each route.
function routeOutline(route) {
  const line = route.segments.flatMap((segment) => segment.coordinates)
  const step = Math.ceil(line.length / 2000)
  return line.filter((_, i) => i % step === 0 || i === line.length - 1)
}

export function useTrip() {
  const [plan, setPlan] = useState(IDLE)
  const [heatmap, setHeatmap] = useState(IDLE)
  const latest = useRef(0) // lets us ignore replies to older searches

  async function load(setState, id, path, body) {
    setState({ status: 'loading' })
    try {
      const data = await post(path, body)
      if (id !== latest.current) return null
      setState({ status: 'ready', data, body })
      return data
    } catch (error) {
      if (id === latest.current) setState({ status: 'error', error: error.message, body })
      return null
    }
  }

  async function planTrip(trip) {
    const id = ++latest.current
    setHeatmap(IDLE)
    const result = await load(setPlan, id, 'plan', trip)
    if (!result) return
    load(setHeatmap, id, 'heatmap', {
      routes: result.routes.map(routeOutline),
      departure_time: trip.departure_time,
      load_weight_lb: trip.load_weight_lb,
    })
  }

  const retryHeatmap = () => load(setHeatmap, latest.current, 'heatmap', heatmap.body)

  return { plan, heatmap, planTrip, retryHeatmap }
}

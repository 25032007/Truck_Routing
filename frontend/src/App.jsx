import { useCallback, useEffect, useState } from 'react'
import { wakeServer } from './api.js'
import Checkpoints from './components/Checkpoints.jsx'
import MapView from './components/MapView.jsx'
import RouteList from './components/RouteList.jsx'
import TripForm from './components/TripForm.jsx'
import { useTrip } from './useTrip.js'

export default function App() {
  const { plan, heatmap, planTrip, retryHeatmap } = useTrip()
  const [view, setView] = useState({})
  const select = useCallback((routeId, checkpoint) => setView({ routeId, checkpoint }), [])
  const data = plan.data
  // Until the driver picks one, show the best ranked route.
  const selected = data?.routes.find((route) => route.id === view.routeId) ?? data?.routes[0]

  useEffect(() => {
    wakeServer()
  }, [])

  function search(trip) {
    setView({})
    planTrip(trip)
  }

  return (
    <div className="app">
      <aside className="panel">
        <header>
          <h1>Weather-Aware Truck Routing</h1>
          <p className="muted">Compare routes by the weather you will meet on the way.</p>
        </header>
        <TripForm loading={plan.status === 'loading'} onSubmit={search} />
        {plan.status === 'idle' && (
          <p className="notice">Enter your trip to see up to three truck routes and the safest one.</p>
        )}
        {plan.status === 'loading' && (
          <p className="notice" role="status">
            Checking routes and forecasts. The first search can take up to a minute.
          </p>
        )}
        {plan.status === 'error' && <p className="notice error" role="alert">{plan.error}</p>}
        {data && (
          <>
            <RouteList plan={data} selectedId={selected.id} onSelect={select} />
            <Checkpoints route={selected} activeIndex={view.checkpoint} onSelect={select} />
          </>
        )}
      </aside>
      <MapView
        plan={data}
        selectedId={selected?.id}
        view={view}
        onSelect={select}
        heatmap={heatmap}
        onRetryHeatmap={retryHeatmap}
      />
    </div>
  )
}

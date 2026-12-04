import { useCallback, useEffect, useState } from 'react'
import { wakeServer } from './api.js'
import Checkpoints from './components/Checkpoints.jsx'
import { BrandIcon, EditIcon } from './components/Icons.jsx'
import MapView from './components/MapView.jsx'
import RouteList from './components/RouteList.jsx'
import TripForm from './components/TripForm.jsx'
import { useTrip } from './useTrip.js'

const SAMPLES = [
  { origin: 'Dallas, TX', destination: 'Denver, CO', load_weight_lb: 30000, interval_miles: 25 },
  { origin: 'Los Angeles, CA', destination: 'New York, NY', load_weight_lb: 30000, interval_miles: 50 },
]

const STATUS_TEXT = {
  idle: 'Ready',
  loading: 'Routing',
  error: 'Error',
  ready: 'Active',
}

export default function App() {
  const { plan, heatmap, planTrip, retryHeatmap } = useTrip()
  const [view, setView] = useState({})
  const [lastTrip, setLastTrip] = useState(null)
  const [editing, setEditing] = useState(true)
  const select = useCallback((routeId, checkpoint) => setView({ routeId, checkpoint }), [])
  const data = plan.data
  // Until the driver picks one, show the best ranked route.
  const selected = data?.routes.find((route) => route.id === view.routeId) ?? data?.routes[0]

  useEffect(() => {
    wakeServer()
  }, [])

  function search(trip) {
    setView({})
    setLastTrip(trip)
    setEditing(false)
    planTrip(trip)
  }

  function runSample(sample) {
    search({
      ...sample,
      departure_time: new Date(Date.now() + 3600 * 1000).toISOString(),
    })
  }

  const showForm = editing || plan.status !== 'ready'

  return (
    <div className="app">
      <aside className="panel">
        <header className="brand-header">
          <div className="brand-mark" aria-hidden="true">
            <BrandIcon />
          </div>
          <div className="brand-copy">
            <h1>Weather-Aware Truck Routing</h1>
            <p className="muted">Forecast-ranked corridors for commercial loads</p>
          </div>
          <span className={`status-pill ${plan.status}`}>{STATUS_TEXT[plan.status]}</span>
        </header>

        {showForm ? (
          <TripForm key={lastTrip?.origin + lastTrip?.destination} loading={plan.status === 'loading'} initial={lastTrip} onSubmit={search} />
        ) : (
          <div className="trip-summary">
            <div className="trip-summary-info">
              <strong>
                {lastTrip.origin} → {lastTrip.destination}
              </strong>
              <span className="muted">
                {lastTrip.load_weight_lb.toLocaleString()} lb · Every {lastTrip.interval_miles} mi
              </span>
            </div>
            <button type="button" className="edit-btn" onClick={() => setEditing(true)}>
              <EditIcon />
              Edit
            </button>
          </div>
        )}

        {plan.status === 'idle' && (
          <div className="welcome-card">
            <p className="welcome-title">Plan a weather-safe corridor</p>
            <p className="muted">
              Compares up to three legal truck routes and scores wind, rain, and snow at each checkpoint ETA.
            </p>
            <div className="sample-list">
              <span className="sample-label">Try a sample trip:</span>
              {SAMPLES.map((sample) => (
                <button
                  key={sample.origin}
                  type="button"
                  className="sample-chip"
                  onClick={() => runSample(sample)}
                >
                  {sample.origin} → {sample.destination}
                </button>
              ))}
            </div>
          </div>
        )}

        {plan.status === 'loading' && (
          <div className="loading-card" role="status">
            <div className="skeleton-line wide" />
            <div className="skeleton-line medium" />
            <p className="muted">Checking truck corridors and hourly weather forecasts…</p>
          </div>
        )}

        {plan.status === 'error' && (
          <p className="notice error" role="alert">
            {plan.error}
          </p>
        )}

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

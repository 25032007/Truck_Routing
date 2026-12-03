import { formatDuration, formatTime, RISKS, routeName } from '../utils.js'

// A to-scale picture of the road: longer routes get longer bars.
function RiskStrip({ route, longest }) {
  return (
    <span className="strip" style={{ width: `${(route.distance_miles / longest) * 100}%` }} aria-hidden="true">
      {route.segments.map((segment, i) => (
        <span
          key={i}
          style={{
            flexGrow: route.checkpoints[i + 1].mile - route.checkpoints[i].mile,
            background: RISKS[segment.risk].color,
          }}
        />
      ))}
    </span>
  )
}

function hazards(route) {
  const parts = RISKS.slice(2)
    .map(({ label }) => ({ label, miles: Math.round(route.miles_by_risk[label]) }))
    .filter(({ miles }) => miles > 0)
    .map(({ label, miles }) => `${miles} mi ${label}`)
  return parts.join(', ') || 'No High, Severe or No Travel miles'
}

export default function RouteList({ plan, selectedId, onSelect }) {
  const longest = Math.max(...plan.routes.map((route) => route.distance_miles))
  const best = plan.recommended_route_id

  return (
    <section aria-label="Route options">
      <div className={best ? 'sign' : 'sign warning'}>
        <h2>{best ? `Take ${routeName(best)}` : 'Delay your trip'}</h2>
        <p>{plan.recommendation_reason}</p>
      </div>
      <p className="places">
        {plan.origin.label} to {plan.destination.label}
      </p>
      {plan.warnings.map((warning) => (
        <p key={warning} className="notice">{warning}</p>
      ))}
      <ul className="routes">
        {plan.routes.map((route) => (
          <li key={route.id}>
            <button className="route-card" aria-pressed={route.id === selectedId} onClick={() => onSelect(route.id)}>
              <span className="row">
                <strong>{routeName(route.id)}</strong>
                {route.id === best && <span className="tag">Recommended</span>}
                {!route.travelable && <span className="tag blocked">Not travelable</span>}
              </span>
              <span className="row stats">
                <b>{formatDuration(route.duration_hours)}</b>
                <b>{Math.round(route.distance_miles)} mi</b>
                <span>Average risk {route.average_risk.toFixed(2)} of 4</span>
              </span>
              <RiskStrip route={route} longest={longest} />
              <span>{hazards(route)}</span>
              <span className="muted">Arrives {formatTime(route.arrival)}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

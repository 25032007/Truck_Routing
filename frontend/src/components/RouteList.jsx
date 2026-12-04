import { formatDuration, formatTime, RISKS, routeName } from '../utils.js'
import { AlertIcon, CheckCircleIcon } from './Icons.jsx'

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
  return parts.join(', ') || 'No High, Severe, or No Travel miles'
}

export default function RouteList({ plan, selectedId, onSelect }) {
  const longest = Math.max(...plan.routes.map((route) => route.distance_miles))
  const best = plan.recommended_route_id

  return (
    <section className="route-section" aria-label="Route options">
      <div className={best ? 'banner' : 'banner warning'}>
        <span className="banner-icon">{best ? <CheckCircleIcon /> : <AlertIcon />}</span>
        <div>
          <h2>{best ? `Take ${routeName(best)}` : 'Delay your trip'}</h2>
          <p>{plan.recommendation_reason}</p>
        </div>
      </div>

      <p className="places">
        <span>{plan.origin.label}</span>
        <span className="arrow" aria-hidden="true">→</span>
        <span>{plan.destination.label}</span>
      </p>

      {plan.warnings.map((warning) => (
        <p key={warning} className="notice warn">
          <AlertIcon />
          <span>{warning}</span>
        </p>
      ))}

      <ul className="routes">
        {plan.routes.map((route) => (
          <li key={route.id}>
            <button className="route-card" aria-pressed={route.id === selectedId} onClick={() => onSelect(route.id)}>
              <span className="row card-head">
                <strong>{routeName(route.id)}</strong>
                {route.id === best && <span className="tag">Recommended</span>}
                {!route.travelable && <span className="tag blocked">Not travelable</span>}
                <span className="risk-score mono">Risk {route.average_risk.toFixed(2)}/4</span>
              </span>
              <span className="row stats mono">
                <b>{formatDuration(route.duration_hours)}</b>
                <span className="sep">·</span>
                <b>{Math.round(route.distance_miles).toLocaleString()} mi</b>
                <span className="arrival">Arrives {formatTime(route.arrival)}</span>
              </span>
              <RiskStrip route={route} longest={longest} />
              <span className="hazard-line">{hazards(route)}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

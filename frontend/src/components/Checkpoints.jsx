import { formatTime, routeName } from '../utils.js'
import RiskChip from './RiskChip.jsx'

export default function Checkpoints({ route, activeIndex, onSelect }) {
  return (
    <section className="checkpoint-list">
      <h3>Checkpoints on {routeName(route.id)}</h3>
      <ol className="checkpoints">
        {route.checkpoints.map((point, i) => (
          <li key={point.mile}>
            <button aria-current={i === activeIndex} onClick={() => onSelect(route.id, i)}>
              <span className="row">
                <strong>Mile {Math.round(point.mile)}</strong>
                <span>{formatTime(point.eta)}</span>
                <RiskChip level={point.risk} />
              </span>
              <span className="muted">
                Wind {Math.round(point.wind_mph)} mph, rain {point.rain_in_hr.toFixed(2)} in/hr,
                snow {point.snow_in_hr.toFixed(2)} in/hr
              </span>
            </button>
          </li>
        ))}
      </ol>
    </section>
  )
}

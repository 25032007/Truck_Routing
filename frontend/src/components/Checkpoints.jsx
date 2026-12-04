import { formatTime, RISKS, routeName } from '../utils.js'
import { RainIcon, SnowIcon, WindIcon } from './Icons.jsx'
import RiskChip from './RiskChip.jsx'

export default function Checkpoints({ route, activeIndex, onSelect }) {
  return (
    <section className="checkpoint-list">
      <div className="section-head">
        <h3>Checkpoints on {routeName(route.id)}</h3>
        <span className="muted mono">{route.checkpoints.length} stops</span>
      </div>
      <ol className="checkpoints">
        {route.checkpoints.map((point, i) => (
          <li key={point.mile}>
            <button aria-current={i === activeIndex} onClick={() => onSelect(route.id, i)}>
              <span className="timeline-node" style={{ background: RISKS[point.risk].color }} aria-hidden="true" />
              <span className="checkpoint-body">
                <span className="row">
                  <strong className="mono">Mi {Math.round(point.mile)}</strong>
                  <span className="eta">{formatTime(point.eta)}</span>
                  <RiskChip level={point.risk} />
                </span>
                <span className="weather-metrics muted mono">
                  <span>
                    <WindIcon /> {Math.round(point.wind_mph)} mph
                  </span>
                  <span className={point.rain_in_hr > 0 ? 'wet' : ''}>
                    <RainIcon /> {point.rain_in_hr.toFixed(2)} in/hr
                  </span>
                  <span className={point.snow_in_hr > 0 ? 'snowy' : ''}>
                    <SnowIcon /> {point.snow_in_hr.toFixed(2)} in/hr
                  </span>
                </span>
              </span>
            </button>
          </li>
        ))}
      </ol>
    </section>
  )
}

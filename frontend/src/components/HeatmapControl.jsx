import { formatTime } from '../utils.js'

export default function HeatmapControl({ heatmap, hour, visible, onChange, onRetry }) {
  if (heatmap.status === 'idle') return null

  return (
    <div className="heat-control">
      {heatmap.status === 'loading' && (
        <p className="heat-status" role="status">
          <span className="spinner dark" aria-hidden="true" />
          Loading weather heatmap…
        </p>
      )}
      {heatmap.status === 'error' && (
        <p className="heat-status" role="alert">
          Heatmap unavailable. {heatmap.error}{' '}
          <button type="button" onClick={onRetry}>
            Try again
          </button>
        </p>
      )}
      {heatmap.status === 'ready' && (
        <>
          <div className="row">
            <label className="switch-label">
              <input
                type="checkbox"
                className="switch-input"
                checked={visible}
                onChange={(e) => onChange({ visible: e.target.checked })}
              />
              <span className="switch-track" aria-hidden="true" />
              Weather risk heatmap
            </label>
            <output className="mono">
              +{hour}h · {formatTime(Date.parse(heatmap.data.start_time) + hour * 3600 * 1000)}
            </output>
          </div>
          <input
            type="range"
            min="0"
            max={heatmap.data.hours}
            value={hour}
            disabled={!visible}
            aria-label="Forecast hours after departure"
            onChange={(e) => onChange({ hour: Number(e.target.value) })}
          />
        </>
      )}
    </div>
  )
}

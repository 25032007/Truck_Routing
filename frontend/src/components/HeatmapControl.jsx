import { formatTime } from '../utils.js'

export default function HeatmapControl({ heatmap, hour, visible, onChange, onRetry }) {
  if (heatmap.status === 'idle') return null

  return (
    <div className="heat-control">
      {heatmap.status === 'loading' && <p role="status">Loading weather heatmap…</p>}
      {heatmap.status === 'error' && (
        <p role="alert">
          Heatmap unavailable. {heatmap.error} <button onClick={onRetry}>Try again</button>
        </p>
      )}
      {heatmap.status === 'ready' && (
        <>
          <div className="row">
            <label>
              <input type="checkbox" checked={visible} onChange={(e) => onChange({ visible: e.target.checked })} />
              Weather risk heatmap
            </label>
            <output>
              +{hour}h, {formatTime(Date.parse(heatmap.data.start_time) + hour * 3600 * 1000)}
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

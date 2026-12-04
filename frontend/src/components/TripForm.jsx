import { useState } from 'react'
import { SwapIcon } from './Icons.jsx'

const HOUR = 3600 * 1000

// <input type="datetime-local"> expects local time without a timezone.
export function toInputValue(time) {
  const offset = new Date(time).getTimezoneOffset() * 60 * 1000
  return new Date(time - offset).toISOString().slice(0, 16)
}

export default function TripForm({ loading, initial, onSubmit }) {
  const [limits] = useState(() => ({
    min: toInputValue(Date.now()),
    max: toInputValue(Date.now() + 14 * 24 * HOUR),
  }))
  const [form, setForm] = useState(() => ({
    origin: initial?.origin ?? '',
    destination: initial?.destination ?? '',
    departure: initial?.departure_time ? toInputValue(Date.parse(initial.departure_time)) : toInputValue(Date.now() + HOUR),
    load: initial?.load_weight_lb ?? 30000,
    interval: initial?.interval_miles ?? 25,
  }))

  const field = (name) => ({
    name,
    value: form[name],
    required: true,
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
  })

  function swapStops() {
    setForm((prev) => ({ ...prev, origin: prev.destination, destination: prev.origin }))
  }

  function submit(event) {
    event.preventDefault()
    onSubmit({
      origin: form.origin.trim(),
      destination: form.destination.trim(),
      departure_time: new Date(form.departure).toISOString(),
      load_weight_lb: Number(form.load),
      interval_miles: Number(form.interval),
    })
  }

  return (
    <form className="trip-form" onSubmit={submit}>
      <div className="route-inputs wide">
        <div className="route-rail" aria-hidden="true">
          <span className="dot origin" />
          <span className="stem" />
          <span className="dot dest" />
        </div>
        <div className="route-fields">
          <label>
            Origin
            <input {...field('origin')} minLength="2" placeholder="Dallas, TX" />
          </label>
          <label>
            Destination
            <input {...field('destination')} minLength="2" placeholder="Denver, CO" />
          </label>
        </div>
        <button
          type="button"
          className="swap-btn"
          onClick={swapStops}
          title="Swap origin and destination"
          aria-label="Swap origin and destination"
        >
          <SwapIcon />
        </button>
      </div>

      <label>
        Departure (local)
        <input {...field('departure')} type="datetime-local" {...limits} />
      </label>
      <label>
        Load weight
        <span className="unit-input">
          <input {...field('load')} type="number" min="0" max="80000" step="1" />
          <span className="unit">lb</span>
        </span>
      </label>

      <fieldset className="wide">
        <legend>Weather check interval</legend>
        {[10, 25, 50].map((miles) => (
          <label key={miles}>
            <input {...field('interval')} type="radio" value={miles} checked={Number(form.interval) === miles} />
            <span>{miles} mi</span>
          </label>
        ))}
      </fieldset>

      <button className="primary wide" disabled={loading}>
        {loading ? (
          <>
            <span className="spinner" aria-hidden="true" />
            Finding safest route…
          </>
        ) : (
          'Find safest route'
        )}
      </button>
    </form>
  )
}

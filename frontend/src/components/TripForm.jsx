import { useState } from 'react'

const HOUR = 3600 * 1000

// <input type="datetime-local"> expects local time without a timezone.
function toInputValue(time) {
  const offset = new Date(time).getTimezoneOffset() * 60 * 1000
  return new Date(time - offset).toISOString().slice(0, 16)
}

export default function TripForm({ loading, onSubmit }) {
  const [limits] = useState(() => ({
    min: toInputValue(Date.now()),
    max: toInputValue(Date.now() + 14 * 24 * HOUR),
  }))
  const [form, setForm] = useState(() => ({
    origin: '',
    destination: '',
    departure: toInputValue(Date.now() + HOUR),
    load: 30000,
    interval: 25,
  }))

  const field = (name) => ({
    name,
    value: form[name],
    required: true,
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
  })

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
      <label className="wide">
        Origin
        <input {...field('origin')} minLength="2" placeholder="Dallas, TX" />
      </label>
      <label className="wide">
        Destination
        <input {...field('destination')} minLength="2" placeholder="Denver, CO" />
      </label>
      <label>
        Departure (your time)
        <input {...field('departure')} type="datetime-local" {...limits} />
      </label>
      <label>
        Load weight (lb)
        <input {...field('load')} type="number" min="0" max="80000" step="1" />
      </label>
      <fieldset className="wide">
        <legend>Check weather every</legend>
        {[10, 25, 50].map((miles) => (
          <label key={miles}>
            <input {...field('interval')} type="radio" value={miles} checked={Number(form.interval) === miles} />
            <span>{miles} miles</span>
          </label>
        ))}
      </fieldset>
      <button className="primary wide" disabled={loading}>
        {loading ? 'Finding routes…' : 'Find safest route'}
      </button>
    </form>
  )
}

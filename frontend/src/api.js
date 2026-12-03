const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

// The API reports problems as {error}, {detail} or {field: [messages]}.
function errorMessage(data, status) {
  const fields = Object.entries(data)
    .map(([field, messages]) => `${field.replaceAll('_', ' ')}: ${[messages].flat().join(' ')}`)
    .join('. ')
  return data.error || data.detail || fields || `The request failed (${status}).`
}

export async function post(path, body) {
  let response
  try {
    response = await fetch(`${API_URL}/api/${path}/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new Error('Cannot reach the server. Check your connection and try again.')
  }
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(errorMessage(data, response.status))
  return data
}

// Free hosting sleeps when idle, so wake it as soon as the page opens.
export const wakeServer = () => fetch(`${API_URL}/api/health/`).catch(() => {})

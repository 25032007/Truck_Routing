// The index of each entry matches the risk level sent by the API.
export const RISKS = [
  { label: 'Low', color: '#2f9e63' },
  { label: 'Moderate', color: '#f2c200' },
  { label: 'High', color: '#f47b20' },
  { label: 'Severe', color: '#d62839' },
  { label: 'No Travel', color: '#6d1b7b' },
]
export const NO_DATA_COLOR = '#8b98a5'

const timeFormat = new Intl.DateTimeFormat('en-US', {
  weekday: 'short',
  month: 'short',
  day: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
})

export const formatTime = (value) => timeFormat.format(new Date(value))

export function formatDuration(hours) {
  const minutes = Math.round(hours * 60)
  return `${Math.floor(minutes / 60)}h ${minutes % 60}m`
}

export const routeName = (id) => id.replace('route-', 'Route ')

const numberFormatter = new Intl.NumberFormat('en-US')

export function formatNumber(value) {
  const number = Number(value)
  return Number.isFinite(number) ? numberFormatter.format(number) : '0'
}

export function formatTime(value, options = {}) {
  if (!value) return '--:--'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '--:--'
  return date.toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    ...options
  })
}

export function formatDateTime(value) {
  if (!value) return 'Never'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Never'
  return date.toLocaleString([], {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  })
}

export function formatRelative(value) {
  if (!value) return 'Never'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Never'
  const seconds = Math.round((Date.now() - date.getTime()) / 1000)
  if (seconds < 30) return 'Just now'
  if (seconds < 60) return `${seconds}s ago`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  return formatDateTime(value)
}

export function formatChartLabel(value, range) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  if (range === '5min') {
    return formatTime(date, { second: '2-digit' })
  }
  if (['30min', '1h', '6h', '12h', '24h'].includes(range)) {
    return formatTime(date)
  }
  if (['2d', '5d', '1w'].includes(range)) {
    return date.toLocaleString([], {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    })
  }
  return date.toLocaleDateString([], { day: '2-digit', month: 'short' })
}

export function formatClockUTC() {
  return `${new Date().toLocaleTimeString('en-GB', {
    timeZone: 'UTC',
    hour12: false
  })} UTC`
}

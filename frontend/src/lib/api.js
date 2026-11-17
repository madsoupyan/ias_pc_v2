import { clearSession, getToken } from './auth'

const API_BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(message, status = 0, data = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

function buildUrl(path) {
  if (/^https?:\/\//i.test(path)) return path
  return `${API_BASE}${path.startsWith('/') ? path : `/${path}`}`
}

function handleUnauthorized() {
  clearSession()
  if (!window.location.pathname.startsWith('/login')) {
    const next = encodeURIComponent(window.location.pathname + window.location.search)
    window.location.assign(`/login?expired=1&redirect=${next}`)
  }
}

async function rawRequest(path, options = {}) {
  const token = getToken()
  const headers = { ...(options.headers || {}) }
  if (token) headers.Authorization = `Bearer ${token}`

  let body = options.body
  if (body !== undefined && body !== null && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(body)
  }

  const response = await fetch(buildUrl(path), { ...options, headers, body })

  // A 401 from the login endpoint means invalid credentials, not an expired
  // session. Let the login view display the backend's error message.
  if (response.status === 401 && !path.startsWith('/api/v1/login')) {
    handleUnauthorized()
    throw new ApiError('Your session has expired. Please sign in again.', 401)
  }

  return response
}

async function parseResponse(response) {
  if (response.status === 204) return null
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return response.json()
  }
  return response.text()
}

export async function request(path, options = {}) {
  const response = await rawRequest(path, options)
  const data = await parseResponse(response)

  if (!response.ok) {
    const message =
      (data && (data.message || data.error)) || `Request failed with status ${response.status}`
    throw new ApiError(message, response.status, data)
  }

  return data
}

export const api = {
  get(path) {
    return request(path)
  },
  post(path, body) {
    return request(path, { method: 'POST', body })
  },
  put(path, body) {
    return request(path, { method: 'PUT', body })
  },
  delete(path) {
    return request(path, { method: 'DELETE' })
  },
  async blob(path) {
    const response = await rawRequest(path)
    if (response.status === 404) return null
    if (!response.ok) {
      const data = await parseResponse(response)
      const message = (data && (data.message || data.error)) || 'Failed to load file'
      throw new ApiError(message, response.status, data)
    }
    return response.blob()
  },
  async download(path, filename) {
    const response = await rawRequest(path)
    if (!response.ok) {
      const data = await parseResponse(response)
      const message = (data && (data.message || data.error)) || 'Download failed'
      throw new ApiError(message, response.status, data)
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  }
}

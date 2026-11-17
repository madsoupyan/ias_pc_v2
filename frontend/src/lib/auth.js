function decodeBase64Url(value) {
  const normalized = value.replace(/-/g, '+').replace(/_/g, '/')
  const padded = normalized + '='.repeat((4 - (normalized.length % 4)) % 4)
  return atob(padded)
}

export function decodeToken(token) {
  if (!token) return null
  try {
    return JSON.parse(decodeBase64Url(token.split('.')[1]))
  } catch (error) {
    return null
  }
}

export function getToken() {
  return localStorage.getItem('token')
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem('user')
    return raw ? JSON.parse(raw) : null
  } catch (error) {
    return null
  }
}

export function isAuthenticated() {
  const token = getToken()
  if (!token) return false
  const payload = decodeToken(token)
  if (!payload || !payload.exp) return false
  return payload.exp * 1000 > Date.now() + 5000
}

export function isAdmin() {
  const user = getStoredUser()
  return user?.role === 'ADMINISTRATOR'
}

export function getUserId() {
  const user = getStoredUser()
  return user?.id ?? null
}

export function setSession(data) {
  localStorage.setItem('token', data.access_token)
  localStorage.setItem('user', JSON.stringify(data.user || {}))
}

export function clearSession() {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
}

import { ref } from 'vue'
import { getUserId } from './auth'

const THEME_STORAGE_PREFIX = 'ias-pc:user-theme:'
const THEME_DARK = 'dark'
const THEME_LIGHT = 'light'

export const theme = ref(THEME_DARK)

function normalizeTheme(value) {
  return value === THEME_LIGHT ? THEME_LIGHT : THEME_DARK
}

function getStorageKey() {
  const userId = getUserId()
  const identifier = userId === undefined || userId === null || userId === '' ? 'guest' : userId

  return `${THEME_STORAGE_PREFIX}${identifier}`
}

function updateColorSchemeMeta(value) {
  const meta = document.querySelector('meta[name="color-scheme"]')

  if (meta) {
    meta.setAttribute('content', value)
  }
}

export function applyTheme(value) {
  const normalizedTheme = normalizeTheme(value)

  document.documentElement.setAttribute('data-theme', normalizedTheme)
  updateColorSchemeMeta(normalizedTheme)
  theme.value = normalizedTheme
}

export function initTheme() {
  let storedTheme = null

  try {
    storedTheme = window.localStorage.getItem(getStorageKey())
  } catch (error) {
    storedTheme = null
  }

  applyTheme(storedTheme || THEME_DARK)
}

export function setTheme(value) {
  const normalizedTheme = normalizeTheme(value)

  try {
    window.localStorage.setItem(getStorageKey(), normalizedTheme)
  } catch (error) {
    // Persisting the theme is best effort; the current page still updates.
  }

  applyTheme(normalizedTheme)
}

export function toggleTheme() {
  setTheme(theme.value === THEME_LIGHT ? THEME_DARK : THEME_LIGHT)
}

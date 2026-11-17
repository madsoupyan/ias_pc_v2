<template>
  <main class="login-page">
    <section class="login-card" aria-labelledby="login-heading">
      <div class="login-card__brand">
        <img class="login-card__logo" :src="iasLogo" alt="IAS logo" />
        <div>
          <p class="login-card__eyebrow">Integrated Automation System</p>
          <h1 id="login-heading">Sign in</h1>
        </div>
      </div>

      <p class="login-card__subtitle">Sign in to the people counting operations dashboard.</p>

      <div v-if="errorMessage" class="alert alert--danger login-card__error" role="alert">
        <i class="bi-exclamation-triangle" aria-hidden="true" />
        <span>{{ errorMessage }}</span>
      </div>

      <form class="login-form" @submit.prevent="handleLogin">
        <div class="login-form__field">
          <label for="login-username">Username</label>
          <input
            id="login-username"
            v-model="username"
            name="username"
            type="text"
            required
            autocomplete="username"
            autocapitalize="none"
            spellcheck="false"
            autofocus
            :disabled="loading"
          />
        </div>

        <div class="login-form__field">
          <label for="login-password">Password</label>
          <div class="login-form__password-control">
            <input
              id="login-password"
              v-model="password"
              name="password"
              :type="showPassword ? 'text' : 'password'"
              required
              autocomplete="current-password"
              :disabled="loading"
            />
            <button
              class="login-form__visibility-toggle"
              type="button"
              :aria-label="showPassword ? 'Hide password' : 'Show password'"
              :aria-pressed="showPassword"
              @click="showPassword = !showPassword"
            >
              <i :class="showPassword ? 'bi-eye-slash' : 'bi-eye'" aria-hidden="true" />
            </button>
          </div>
        </div>

        <button class="login-form__submit" type="submit" :disabled="loading">
          {{ loading ? 'Authenticating...' : 'Sign in' }}
        </button>
      </form>

      <div class="login-card__footer">
        <span class="login-card__meta">MILESIGHT VISION STACK · SECURE ACCESS</span>
        <span class="login-card__meta">IAS PC v1.1.0</span>
      </div>
    </section>
  </main>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import iasLogo from '../assets/ias_logo.svg'
import { api } from '../lib/api'
import { setSession } from '../lib/auth'

const router = useRouter()
const route = useRoute()
const username = ref('')
const password = ref('')
const showPassword = ref(false)
const errorMessage = ref(route.query.expired ? 'Your session expired. Please sign in again.' : '')
const loading = ref(false)

async function handleLogin() {
  errorMessage.value = ''
  loading.value = true

  try {
    const data = await api.post('/api/v1/login', {
      username: username.value.trim(),
      password: password.value
    })
    setSession(data)
    const requested = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    const redirect = requested.startsWith('/') && !requested.startsWith('//') ? requested : '/dashboard'
    router.push(redirect)
  } catch (error) {
    errorMessage.value = error.message || 'Login failed'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  width: 100%;
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  box-sizing: border-box;
  background-color: var(--app-bg);
  background-image: radial-gradient(circle, var(--app-bg-dot) 1px, transparent 1px);
  background-size: 20px 20px;
}

.login-card {
  width: min(100%, 430px);
  padding: 32px;
  box-sizing: border-box;
  background: linear-gradient(145deg, var(--surface-overlay), var(--surface-overlay-alt));
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: 0 24px 60px var(--shadow);
}

.login-card__brand {
  display: flex;
  align-items: center;
  gap: 14px;
}

.login-card__logo {
  width: 56px;
  height: 56px;
  object-fit: contain;
}

.login-card__eyebrow {
  margin: 0 0 4px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.login-card h1 {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 30px;
  font-weight: 700;
  line-height: 1.1;
}

.login-card__subtitle {
  margin: 24px 0 0;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  line-height: 1.5;
}

.login-card__error {
  margin-top: 20px;
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
  margin-top: 26px;
}

.login-form__field {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.login-form__field label {
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  font-weight: 700;
}

.login-form__field input {
  width: 100%;
  height: 44px;
  padding: 10px 12px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  transition: border-color 150ms ease, box-shadow 150ms ease;
}

.login-form__field input:focus {
  outline: none;
  border-color: var(--focus-ring);
  box-shadow: 0 0 0 3px var(--accent-glow-soft);
}

.login-form__field input:disabled {
  cursor: wait;
  opacity: 0.65;
}

.login-form__password-control {
  position: relative;
}

.login-form__password-control input {
  padding-right: 46px;
}

.login-form__visibility-toggle {
  position: absolute;
  top: 50%;
  right: 7px;
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  transform: translateY(-50%);
  background: transparent;
  border: 0;
  border-radius: 4px;
  color: var(--text-muted);
  cursor: pointer;
  font-size: 17px;
}

.login-form__visibility-toggle:hover {
  background-color: var(--surface-hover);
  color: var(--text);
}

.login-form__visibility-toggle:focus-visible,
.login-form__submit:focus-visible {
  outline: 2px solid var(--focus-ring);
  outline-offset: 2px;
}

.login-form__submit {
  min-height: 44px;
  margin-top: 2px;
  padding: 10px 16px;
  background-color: var(--accent);
  border: 1px solid var(--accent);
  border-radius: 7px;
  color: var(--text-on-accent);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  font-weight: 700;
  transition: background-color 150ms ease, border-color 150ms ease, opacity 150ms ease;
}

.login-form__submit:hover:not(:disabled) {
  background-color: var(--accent-hover);
  border-color: var(--accent-hover);
}

.login-form__submit:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.login-card__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 20px;
  padding-top: 18px;
  border-top: 1px solid var(--border);
}

.login-card__meta {
  color: var(--text-subtle);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 10px;
}

@media (max-width: 480px) {
  .login-page {
    padding: 16px;
  }

  .login-card {
    padding: 24px;
  }
}
</style>

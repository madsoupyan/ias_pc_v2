<template>
  <Layout>
    <div class="page">
      <header class="hero">
        <div class="hero__copy">
          <p class="hero__eyebrow">Home / Settings</p>
          <h1>Settings</h1>
          <p class="hero__summary">System-wide configuration for the dashboard and camera data pipeline.</p>
        </div>
      </header>

      <div v-if="error" class="alert alert--danger" role="alert">
        <i class="bi-exclamation-triangle" aria-hidden="true" />
        <span>{{ error }}</span>
      </div>
      <div v-if="success" class="alert alert--success" role="status">
        <i class="bi-check-circle" aria-hidden="true" />
        <span>{{ success }}</span>
      </div>

      <div class="grid-2">
        <article class="panel">
          <header class="panel__header panel__header--bordered">
            <span class="panel__title-text">Dashboard settings</span>
            <span class="chip chip--teal">LIVE CONFIG</span>
          </header>

          <div class="panel__body">
            <div class="field">
              <label class="field__label" for="settings-site-name">Site name</label>
              <input
                id="settings-site-name"
                v-model="form.site_name"
                class="field__control"
                type="text"
                maxlength="120"
              />
            </div>

            <div class="settings-fields">
              <div class="field">
                <label class="field__label" for="settings-threshold">Occupancy threshold (%)</label>
                <input
                  id="settings-threshold"
                  v-model.number="form.occupancy_threshold"
                  class="field__control"
                  type="number"
                  min="1"
                  max="100"
                />
              </div>
              <div class="field">
                <label class="field__label" for="settings-refresh">Refresh interval (seconds)</label>
                <input
                  id="settings-refresh"
                  v-model.number="form.refresh_interval_seconds"
                  class="field__control"
                  type="number"
                  min="5"
                  max="300"
                />
              </div>
            </div>

            <div class="field">
              <label class="field__label" for="settings-timezone">Display timezone</label>
              <input
                id="settings-timezone"
                v-model="form.timezone"
                class="field__control"
                type="text"
                placeholder="UTC"
              />
              <p class="field__hint">Reserved for report and display formatting.</p>
            </div>

            <div class="field__actions">
              <button class="btn btn--secondary" type="button" @click="reset">Reset</button>
              <button class="btn btn--primary" type="button" :disabled="saving" @click="save">
                {{ saving ? 'Saving...' : 'Save settings' }}
              </button>
            </div>
          </div>
        </article>

        <div class="side-stack">
          <article class="panel">
            <header class="panel__header panel__header--bordered">
              <span class="panel__title-text">Camera ingest endpoint</span>
              <span class="chip chip--blue">HTTP POST</span>
            </header>
            <div class="panel__body">
              <div class="code-block">{{ ingestUrl }}</div>
              <p class="settings-copy">
                Configure the Milesight camera to POST its people-counting JSON to this URL.
                The request must include the configured ingest token in an
                <code>X-Ingest-Token</code> header or a <code>?token=</code> query parameter.
              </p>
              <p class="settings-note">
                The token itself is stored only in the backend environment and is never exposed
                by the API.
              </p>
            </div>
          </article>

          <article class="panel">
            <header class="panel__header panel__header--bordered">
              <span class="panel__title-text">Connection test</span>
              <button
                class="btn btn--secondary btn--small"
                type="button"
                :disabled="testing"
                @click="testConnection"
              >
                {{ testing ? 'Testing...' : 'Run test' }}
              </button>
            </header>
            <div class="panel__body">
              <div v-if="health" class="settings-health">
                <div v-for="(check, key) in health.checks" :key="key" class="settings-health__row">
                  <span class="settings-health__label">{{ key }}</span>
                  <span class="settings-health__status" :class="statusClass(check.status)">
                    {{ check.status }}{{ check.latency_ms ? ` · ${check.latency_ms} ms` : '' }}
                  </span>
                </div>
                <div class="settings-health__row settings-health__row--total">
                  <span class="settings-health__label">Cameras</span>
                  <span class="settings-health__muted">
                    {{ health.cameras.online }} / {{ health.cameras.total }} online
                  </span>
                </div>
              </div>
              <div v-else class="empty-state settings-empty">
                Run a test to inspect backend services.
              </div>
            </div>
          </article>
        </div>
      </div>
    </div>
  </Layout>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import Layout from '../components/Layout.vue'
import { api } from '../lib/api'

const form = reactive({
  site_name: 'Integrated Automation System',
  occupancy_threshold: 80,
  refresh_interval_seconds: 15,
  timezone: 'UTC'
})
const original = ref(null)
const error = ref('')
const success = ref('')
const saving = ref(false)
const testing = ref(false)
const health = ref(null)

const ingestUrl = computed(() => `${window.location.origin}/milesight`)

function apply(values) {
  form.site_name = values.site_name
  form.occupancy_threshold = Number(values.occupancy_threshold)
  form.refresh_interval_seconds = Number(values.refresh_interval_seconds)
  form.timezone = values.timezone
}

function statusClass(status) {
  if (status === 'ok') return 'settings-health__status--ok'
  if (status === 'disabled') return 'settings-health__status--disabled'
  return 'settings-health__status--down'
}

async function fetchSettings() {
  try {
    const values = await api.get('/api/v1/settings')
    original.value = values
    apply(values)
  } catch (err) {
    error.value = err.message
  }
}

function reset() {
  if (original.value) apply(original.value)
  error.value = ''
  success.value = ''
}

async function save() {
  error.value = ''
  success.value = ''
  saving.value = true
  try {
    const data = await api.put('/api/v1/settings', {
      site_name: form.site_name,
      occupancy_threshold: Number(form.occupancy_threshold),
      refresh_interval_seconds: Number(form.refresh_interval_seconds),
      timezone: form.timezone
    })
    original.value = data.settings
    apply(data.settings)
    success.value = 'Settings saved successfully'
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function testConnection() {
  error.value = ''
  testing.value = true
  try {
    health.value = await api.get('/api/v1/health')
  } catch (err) {
    health.value = null
    error.value = err.message
  } finally {
    testing.value = false
  }
}

onMounted(fetchSettings)
</script>

<style scoped>
.settings-fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 15px;
}

.settings-copy {
  margin: 0;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  line-height: 1.5;
}

.settings-copy code {
  padding: 1px 5px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border);
  border-radius: 4px;
  color: var(--text-soft);
  font-size: 12px;
}

.settings-note {
  margin: 0;
  color: var(--text-subtle);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  line-height: 1.5;
}

.settings-health {
  display: flex;
  flex-direction: column;
}

.settings-health__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 7px 0;
  border-bottom: 1px solid var(--border);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
}

.settings-health__row:last-child {
  border-bottom: 0;
}

.settings-health__row--total {
  margin-top: 6px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}

.settings-health__label {
  color: var(--text-soft);
  text-transform: capitalize;
}

.settings-health__status {
  font-weight: 700;
}

.settings-health__status--ok { color: var(--positive); }
.settings-health__status--disabled { color: var(--text-subtle); }
.settings-health__status--down { color: var(--danger-indicator); }

.settings-health__muted {
  color: var(--text-muted);
}

.settings-empty {
  padding: 18px 0;
}
</style>

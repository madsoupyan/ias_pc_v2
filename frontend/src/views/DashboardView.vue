<template>
  <Layout>
    <div class="page">
      <header class="hero">
        <div class="hero__copy">
          <p class="hero__eyebrow">Home / Operations</p>
          <h1>Operations overview</h1>
          <p class="hero__summary">
            Live entry, exit and occupancy data across every configured camera.
            <span class="text-subtle">
              Showing {{ selectedRangeLabel }}<span v-if="selectedRange !== 'custom'"> · compared with {{ comparisonLabel }}</span>.
            </span>
          </p>
        </div>
        <div class="hero__meta">
          <span class="live-indicator">
            <span class="live-indicator__dot" aria-hidden="true" />
            LIVE
          </span>
          <span>UPDATED {{ lastUpdated }}</span>
          <button
            class="icon-button"
            :class="{ 'icon-button--spin': loading }"
            type="button"
            aria-label="Refresh dashboard"
            title="Refresh dashboard"
            :disabled="loading"
            @click="refreshAll"
          >
            <i class="bi-arrow-clockwise" aria-hidden="true" />
          </button>
          <button class="btn btn--secondary" type="button" @click="showReportModal = true">
            <i class="bi-file-earmark-text" aria-hidden="true" />
            Generate report
          </button>
        </div>
      </header>

      <div class="dashboard-toolbar">
        <label class="dashboard-toolbar__range">
          <i class="bi-clock" aria-hidden="true" />
          <select v-model="selectedRange" class="dashboard-toolbar__select" @change="onRangeChange">
            <option v-for="option in rangeOptions" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
        </label>

        <div v-if="selectedRange === 'custom'" class="dashboard-toolbar__custom">
          <span class="dashboard-toolbar__label">CUSTOM RANGE</span>
          <input v-model="customStart" class="field__control dashboard-toolbar__datetime" type="datetime-local" />
          <span class="text-subtle">to</span>
          <input v-model="customEnd" class="field__control dashboard-toolbar__datetime" type="datetime-local" />
          <button class="btn btn--primary btn--small" type="button" @click="applyCustomRange">
            Apply
          </button>
        </div>
      </div>

      <div v-if="error" class="alert alert--danger" role="alert">
        <i class="bi-exclamation-triangle" aria-hidden="true" />
        <span>{{ error }}</span>
        <button type="button" @click="refreshAll">Retry</button>
      </div>

      <section class="metrics" aria-label="Operational summary">
        <article class="metric-card metric-card--blue">
          <div class="metric-card__topline">
            <span class="metric-card__label">Entry</span>
            <i class="metric-card__icon bi-box-arrow-in-right" aria-hidden="true" />
          </div>
          <strong class="metric-card__value">{{ formatNumber(totalIn) }}</strong>
          <span class="metric-card__detail">people in range</span>
        </article>

        <article class="metric-card metric-card--teal">
          <div class="metric-card__topline">
            <span class="metric-card__label">Exit</span>
            <i class="metric-card__icon bi-box-arrow-right" aria-hidden="true" />
          </div>
          <strong class="metric-card__value">{{ formatNumber(totalOut) }}</strong>
          <span class="metric-card__detail">people in range</span>
        </article>

        <article class="metric-card" :class="occupancyAlert ? 'metric-card--red' : 'metric-card--teal'">
          <div class="metric-card__topline">
            <span class="metric-card__label" title="Occupancy at the end of the selected range">Occupancy</span>
            <i class="metric-card__icon bi-people" aria-hidden="true" />
          </div>
          <strong class="metric-card__value">{{ formatNumber(occupancy) }}</strong>
          <span v-if="occupancySamples > 0" class="metric-card__detail">
            Peak {{ formatNumber(occupancyPeak) }} · Avg {{ formatNumber(occupancyAvg) }} in range
          </span>
          <span v-else class="metric-card__detail">No occupancy samples in range</span>
          <span class="dashboard-metric__footnote">{{ formatNumber(traffic) }} total traffic</span>
        </article>

        <article class="metric-card" :class="increaseRate >= 0 ? 'metric-card--teal' : 'metric-card--red'">
          <div class="metric-card__topline">
            <span class="metric-card__label">Increase rate</span>
            <i
              class="metric-card__icon"
              :class="increaseRate >= 0 ? 'bi-graph-up-arrow' : 'bi-graph-down-arrow'"
              aria-hidden="true"
            />
          </div>
          <strong class="metric-card__value">
            {{ increaseRate >= 0 ? '+' : '' }}{{ increaseRate }}%
          </strong>
          <span class="metric-card__detail">vs {{ comparisonLabel }}</span>
        </article>

        <article class="metric-card" :class="camerasTotal > 0 && camerasOnline === camerasTotal ? 'metric-card--teal' : 'metric-card--amber'">
          <div class="metric-card__topline">
            <span class="metric-card__label">Cameras online</span>
            <i class="metric-card__icon bi-broadcast" aria-hidden="true" />
          </div>
          <strong class="metric-card__value">
            {{ camerasOnline }}<span class="metric-card__total">/{{ camerasTotal }}</span>
          </strong>
          <span class="metric-card__detail">
            {{ camerasTotal === 0 ? 'no cameras configured' : 'reporting devices' }}
          </span>
        </article>
      </section>

      <section class="grid-main">
        <article class="panel">
          <header class="panel__header">
            <div class="panel__title">
              <h2>People counting trend</h2>
              <span class="panel__title-subtitle">In vs out · {{ selectedRangeLabel }}</span>
            </div>
            <span class="dashboard-updated">{{ loading ? 'UPDATING...' : `UPDATED ${lastUpdated}` }}</span>
          </header>
          <div class="dashboard-chart">
            <canvas ref="chartCanvas"></canvas>
          </div>
        </article>

        <div class="side-stack">
          <article class="panel">
            <header class="panel__header panel__header--bordered">
              <span class="panel__title-text">Service health</span>
              <span class="chip chip--neutral">{{ healthChecks.length }} CHECKS</span>
            </header>
            <div class="panel__body">
              <div v-if="healthChecks.length" class="health-list">
                <div v-for="check in healthChecks" :key="check.key" class="health-row">
                  <span class="health-row__label">{{ check.label }}</span>
                  <span class="health-row__status" :class="statusClass(check.status)">
                    {{ check.status === 'ok' ? `${check.latency_ms ?? '—'} ms` : check.status }}
                  </span>
                </div>
              </div>
              <div v-else class="empty-state dashboard-empty">Connecting to services...</div>
            </div>
          </article>

          <article class="panel">
            <header class="panel__header panel__header--bordered">
              <span class="panel__title-text">Recent events</span>
              <span class="chip chip--neutral">{{ events.length }} SHOWN</span>
            </header>
            <div class="panel__body">
              <div v-if="events.length" class="event-list">
                <div v-for="event in events" :key="event.id" class="event-row">
                  <span class="event-row__time">{{ event.time }}</span>
                  <span class="event-row__message">{{ event.message }}</span>
                  <span class="chip" :class="event.type === 'entry' ? 'chip--teal' : 'chip--blue'">
                    {{ event.type.toUpperCase() }}
                  </span>
                </div>
              </div>
              <div v-else class="empty-state dashboard-empty">No events recorded yet.</div>
            </div>
          </article>

          <article v-if="occupancyAlert" class="panel panel--alert">
            <header class="panel__header panel__header--bordered">
              <span class="panel__title-text panel__title-text--danger">Occupancy alert</span>
              <span class="chip chip--red">{{ occupancyPct }}%</span>
            </header>
            <div class="panel__body">
              <p class="dashboard-alert-copy">
                Occupancy at the end of the selected range has reached the configured
                {{ threshold }}% threshold.
              </p>
            </div>
          </article>
        </div>
      </section>
    </div>

    <!-- Live Event Toast Notification -->
    <transition name="toast-slide">
      <div v-if="toastNotification" class="dashboard-toast" role="status">
        <div class="dashboard-toast__icon">
          <i :class="toastNotification.type === 'entry' ? 'bi-box-arrow-in-right' : 'bi-box-arrow-right'" aria-hidden="true" />
        </div>
        <div class="dashboard-toast__content">
          <span class="dashboard-toast__title">New event recorded</span>
          <span class="dashboard-toast__message">{{ toastNotification.message }}</span>
        </div>
        <span class="chip" :class="toastNotification.type === 'entry' ? 'chip--teal' : 'chip--blue'">
          {{ toastNotification.type.toUpperCase() }}
        </span>
        <button class="dashboard-toast__close" type="button" @click="toastNotification = null">
          <i class="bi-x" aria-hidden="true" />
        </button>
      </div>
    </transition>

    <ReportCard v-if="showReportModal" @close="showReportModal = false" />
  </Layout>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import Chart from 'chart.js/auto'
import Layout from '../components/Layout.vue'
import ReportCard from '../components/ReportCard.vue'
import { api } from '../lib/api'
import { formatChartLabel, formatNumber } from '../lib/format'

const rangeOptions = [
  { value: '5min', label: 'Last 5 minutes' },
  { value: '30min', label: 'Last 30 minutes' },
  { value: '1h', label: 'Last 1 hour' },
  { value: '6h', label: 'Last 6 hours' },
  { value: '12h', label: 'Last 12 hours' },
  { value: '24h', label: 'Last 24 hours' },
  { value: '2d', label: 'Last 2 days' },
  { value: '5d', label: 'Last 5 days' },
  { value: '1w', label: 'Last 1 week' },
  { value: '1m', label: 'Last 1 month' },
  { value: '6m', label: 'Last 6 months' },
  { value: '1y', label: 'Last 1 year' },
  { value: 'custom', label: 'Custom range...' }
]

const chartCanvas = ref(null)
let chartInstance = null
const showReportModal = ref(false)
const selectedRange = ref('1h')
const customStart = ref('')
const customEnd = ref('')
const analytics = ref({ totals: {}, time_series: [] })
const increaseRate = ref(0)
const cameras = ref([])
const events = ref([])
const health = ref(null)
const settings = ref({ occupancy_threshold: 80, refresh_interval_seconds: 15 })
const error = ref('')
const loading = ref(false)
const lastUpdated = ref('never')

// Toast notification state
const toastNotification = ref(null)
const lastKnownEventId = ref(null)
let toastTimer = null

let refreshTimer = null
let currentInterval = 0
let analyticsRequestId = 0

const totalIn = computed(() => Number(analytics.value.totals?.in || 0))
const totalOut = computed(() => Number(analytics.value.totals?.out || 0))
const occupancy = computed(() => Number(analytics.value.totals?.occupancy || 0))
const occupancyPeak = computed(() => analytics.value.totals?.occupancy_peak)
const occupancyAvg = computed(() => analytics.value.totals?.occupancy_avg)
const occupancySamples = computed(() =>
  Number(analytics.value.totals?.occupancy_samples || 0)
)
const traffic = computed(() =>
  Number((analytics.value.totals?.traffic ?? analytics.value.totals?.sum) || 0)
)
const capacity = computed(() => Number(analytics.value.totals?.capacity || 0))
const occupancyPct = computed(() =>
  capacity.value > 0 ? Math.round((occupancy.value / capacity.value) * 100) : null
)
const threshold = computed(() => Number(settings.value.occupancy_threshold || 80))
const selectedRangeLabel = computed(() => {
  if (selectedRange.value === 'custom') return 'Custom range'
  return rangeOptions.find((option) => option.value === selectedRange.value)?.label || 'Custom range'
})
const comparisonLabel = computed(() => {
  if (selectedRange.value === 'custom') return 'previous period'
  return `previous ${selectedRangeLabel.value.replace(/^Last /, '').toLowerCase()}`
})
const occupancyAlert = computed(
  () => occupancyPct.value !== null && occupancyPct.value >= threshold.value
)
const camerasOnline = computed(() => cameras.value.filter((camera) => camera.online).length)
const camerasTotal = computed(() => cameras.value.length)

const healthChecks = computed(() => {
  const labels = { database: 'Database', influxdb: 'InfluxDB', mediamtx: 'MediaMTX' }
  return Object.entries(health.value?.checks || {}).map(([key, check]) => ({
    key,
    label: labels[key] || key,
    ...check
  }))
})

function statusClass(status) {
  if (status === 'ok') return 'status--ok'
  if (status === 'disabled') return 'status--disabled'
  if (status === 'degraded') return 'status--degraded'
  return 'status--down'
}

async function fetchSettings() {
  try {
    settings.value = await api.get('/api/v1/settings')
  } catch (err) {
    // Defaults are safe.
  }
}

async function fetchAnalytics() {
  const requestId = ++analyticsRequestId
  let url = `/api/v1/analytics?range=${encodeURIComponent(selectedRange.value)}`
  if (selectedRange.value === 'custom') {
    if (!customStart.value || !customEnd.value) {
      throw new Error('Select a start and end date for the custom range')
    }
    const start = new Date(customStart.value)
    const end = new Date(customEnd.value)
    if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime()) || end <= start) {
      throw new Error('The custom range end must be after the start')
    }
    url = `/api/v1/analytics?range=custom&start=${encodeURIComponent(start.toISOString())}&end=${encodeURIComponent(end.toISOString())}`
  }

  const data = await api.get(url)
  if (requestId !== analyticsRequestId) return
  analytics.value = data
  increaseRate.value = Number(data.increase_rate || 0)
  lastUpdated.value = new Date().toLocaleTimeString([], { hour12: false })
  renderChart()
}

async function fetchCameras() {
  cameras.value = await api.get('/api/v1/cameras')
}

async function fetchEvents() {
  const data = await api.get('/api/v1/events?limit=5')
  const newEvents = data.events || []
  
  if (newEvents.length > 0) {
    const topEvent = newEvents[0]
    // If we have a previous recorded top event ID and a newer ID comes in, trigger toast notification
    if (lastKnownEventId.value !== null && topEvent.id > lastKnownEventId.value) {
      triggerToast(topEvent)
    }
    lastKnownEventId.value = topEvent.id
  }
  
  events.value = newEvents
}

function triggerToast(eventItem) {
  toastNotification.value = eventItem
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toastNotification.value = null
  }, 5000)
}

async function fetchHealth() {
  health.value = await api.get('/api/v1/health')
}

async function refreshAll() {
  loading.value = true
  error.value = ''
  const results = await Promise.allSettled([
    fetchAnalytics(),
    fetchCameras(),
    fetchEvents(),
    fetchHealth()
  ])
  const failed = results.find((result) => result.status === 'rejected')
  if (failed) {
    error.value = failed.reason?.message || 'Failed to refresh dashboard data'
  }
  lastUpdated.value = new Date().toLocaleTimeString([], { hour12: false })
  loading.value = false
}

function onRangeChange() {
  if (selectedRange.value === 'custom') return
  error.value = ''
  loading.value = true
  fetchAnalytics()
    .catch((err) => {
      error.value = err.message
    })
    .finally(() => {
      loading.value = false
    })
}

function applyCustomRange() {
  error.value = ''
  loading.value = true
  fetchAnalytics()
    .catch((err) => {
      error.value = err.message
    })
    .finally(() => {
      loading.value = false
    })
}

function initChart() {
  if (!chartCanvas.value || chartInstance) return
  chartInstance = new Chart(chartCanvas.value, {
    type: 'line',
    data: {
      labels: [],
      datasets: [
        {
          label: 'In',
          data: [],
          borderColor: '#94b9e8',
          backgroundColor: 'rgba(148, 185, 232, 0.12)',
          fill: true,
          tension: 0.3,
          pointRadius: 2
        },
        {
          label: 'Out',
          data: [],
          borderColor: '#7ed6c4',
          backgroundColor: 'rgba(126, 214, 196, 0.12)',
          fill: true,
          tension: 0.3,
          pointRadius: 2
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      animation: { duration: 200 },
      scales: {
        x: {
          ticks: { color: '#77777a', maxTicksLimit: 12, maxRotation: 0 },
          grid: { color: 'rgba(128, 128, 130, 0.22)' }
        },
        y: {
          beginAtZero: true,
          ticks: { color: '#77777a', precision: 0 },
          grid: { color: 'rgba(128, 128, 130, 0.22)' }
        }
      },
      plugins: {
        legend: { labels: { color: '#a3a3a6', boxWidth: 12 } },
        tooltip: {
          backgroundColor: '#1d1d1f',
          borderColor: '#4a4a4d',
          borderWidth: 1,
          titleColor: '#ffffff',
          bodyColor: '#d8d8da'
        }
      }
    }
  })
}

function renderChart() {
  initChart()
  if (!chartInstance) return

  const buckets = new Map()
  for (const point of analytics.value.time_series || []) {
    if (!point.time) continue
    if (!buckets.has(point.time)) {
      buckets.set(point.time, { time: point.time, in: 0, out: 0 })
    }
    const bucket = buckets.get(point.time)
    if (point.field === 'human_in') bucket.in += Number(point.value) || 0
    if (point.field === 'human_out') bucket.out += Number(point.value) || 0
  }

  const rows = Array.from(buckets.values()).sort(
    (a, b) => new Date(a.time).getTime() - new Date(b.time).getTime()
  )
  chartInstance.data.labels = rows.map((row) => formatChartLabel(row.time, selectedRange.value))
  chartInstance.data.datasets[0].data = rows.map((row) => row.in)
  chartInstance.data.datasets[1].data = rows.map((row) => row.out)
  chartInstance.update()
}

function startPolling() {
  const seconds = Math.max(5, Number(settings.value.refresh_interval_seconds || 15))
  if (refreshTimer && currentInterval === seconds) return
  if (refreshTimer) clearInterval(refreshTimer)
  currentInterval = seconds
  refreshTimer = setInterval(() => {
    if (selectedRange.value !== 'custom') refreshAll()
  }, seconds * 1000)
}

onMounted(async () => {
  await fetchSettings()
  initChart()
  await refreshAll()
  startPolling()
})

onUnmounted(() => {
  if (refreshTimer) clearInterval(refreshTimer)
  if (toastTimer) clearTimeout(toastTimer)
  if (chartInstance) chartInstance.destroy()
  chartInstance = null
})
</script>

<style scoped>
.dashboard-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px 20px;
  padding: 11px 18px;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.dashboard-toolbar__range {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  color: var(--text-muted);
  font-size: 13px;
}

.dashboard-toolbar__range i {
  color: var(--accent-text);
  font-size: 15px;
}

.dashboard-toolbar__select {
  background: transparent;
  border: 0;
  color: var(--text);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  font-weight: 700;
  outline: none;
}

.dashboard-toolbar__select option {
  background-color: var(--surface);
  color: var(--text);
}

.dashboard-toolbar__custom {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.dashboard-toolbar__label {
  color: var(--text-muted);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.dashboard-toolbar__datetime {
  width: auto;
  height: 36px;
  font-size: 13px;
}

.dashboard-metric__footnote {
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
}

.dashboard-updated {
  color: var(--text-subtle);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  white-space: nowrap;
}

.dashboard-chart {
  position: relative;
  height: 280px;
  margin-top: 15px;
}

.health-list,
.event-list {
  display: flex;
  flex-direction: column;
}

.health-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 7px 0;
  border-bottom: 1px solid var(--border);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
}

.health-row:last-child,
.event-row:last-child {
  border-bottom: 0;
}

.health-row__label {
  color: var(--text-soft);
}

.health-row__status {
  font-weight: 700;
}

.status--ok { color: var(--positive); }
.status--disabled { color: var(--text-subtle); }
.status--degraded { color: var(--warning); }
.status--down { color: var(--danger-indicator); }

.event-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 0;
  border-bottom: 1px solid var(--border);
  font-size: 12px;
}

.event-row__time {
  flex: 0 0 auto;
  color: var(--text-subtle);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
}

.event-row__message {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  color: var(--text-soft);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dashboard-empty {
  padding: 18px 0;
}

.panel--alert {
  background-color: var(--danger-bg-subtle);
  border-color: var(--danger-border-indicator);
}

.panel__title-text--danger {
  color: var(--danger-text);
}

.dashboard-alert-copy {
  margin: 0;
  color: var(--danger-text-soft);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  line-height: 1.45;
}

/* Toast Notification Styles (Top-Center) */
.dashboard-toast {
  position: fixed;
  top: 24px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 1000;
  display: flex;
  align-items: center;
  gap: 12px;
  max-width: 450px;
  width: 90%;
  padding: 14px 18px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  box-shadow: 0 10px 25px rgba(0, 0, 0, 0.3);
}

.dashboard-toast__icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--accent-text);
  font-size: 16px;
  flex-shrink: 0;
}

.dashboard-toast__content {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1;
}

.dashboard-toast__title {
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  font-weight: 700;
}

.dashboard-toast__message {
  color: var(--text-soft);
  font-size: 11px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dashboard-toast__close {
  background: transparent;
  border: 0;
  color: var(--text-subtle);
  cursor: pointer;
  font-size: 16px;
  padding: 0;
  display: flex;
  align-items: center;
}

.dashboard-toast__close:hover {
  color: var(--text);
}

.toast-slide-enter-active,
.toast-slide-leave-active {
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}

.toast-slide-enter-from,
.toast-slide-leave-to {
  opacity: 0;
  transform: translate(-50%, -20px);
}
</style>

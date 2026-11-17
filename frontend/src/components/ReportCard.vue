<template>
  <div class="modal-overlay">
    <section class="modal modal--wide">
      <header class="modal__header no-print">
        <h3 class="modal__title">Report parameters</h3>
        <button class="modal__close" type="button" aria-label="Close" @click="$emit('close')">
          <i class="bi-x-lg" aria-hidden="true" />
        </button>
      </header>

      <div class="modal__body no-print">
        <div v-if="error" class="alert alert--danger" role="alert">
          <i class="bi-exclamation-triangle" aria-hidden="true" />
          <span>{{ error }}</span>
        </div>
      </div>

      <div v-if="!generated" class="modal__body">
        <div class="field">
          <span class="field__label">Report type</span>
          <div class="report-types">
            <button
              v-for="option in reportTypes"
              :key="option.value"
              class="toggle-btn"
              :class="{ 'toggle-btn--active': selectedType === option.value }"
              type="button"
              @click="selectedType = option.value"
            >
              {{ option.label }}
            </button>
          </div>
        </div>

        <div v-if="selectedType === 'custom'" class="report-range">
          <div class="field">
            <label class="field__label" for="report-start">Start</label>
            <input id="report-start" v-model="customStart" class="field__control" type="datetime-local" />
          </div>
          <div class="field">
            <label class="field__label" for="report-end">End</label>
            <input id="report-end" v-model="customEnd" class="field__control" type="datetime-local" />
          </div>
        </div>

        <div class="field__actions">
          <button class="btn btn--secondary" type="button" @click="$emit('close')">Cancel</button>
          <button class="btn btn--primary" type="button" :disabled="loading" @click="generate">
            {{ loading ? 'Generating...' : 'Generate report' }}
          </button>
        </div>
      </div>

      <div v-else class="modal__body">
        <div class="print-area report-sheet">
          <div class="report-sheet__header">
            <p class="report-sheet__eyebrow">Integrated Automation System</p>
            <h2 class="report-sheet__title">{{ report.type.toUpperCase() }} PEOPLE COUNTING REPORT</h2>
            <p class="report-sheet__period">{{ report.period.label }}</p>
          </div>

          <div class="report-totals">
            <div class="stat-tile">
              <span class="stat-tile__label">Entry </span>
              <strong class="stat-tile__value">{{ formatNumber(report.totals.in) }}</strong>
            </div>
            <div class="stat-tile">
              <span class="stat-tile__label">Exit </span>
              <strong class="stat-tile__value">{{ formatNumber(report.totals.out) }}</strong>
            </div>
            <div class="stat-tile">
              <span class="stat-tile__label">Occupancy </span>
              <strong class="stat-tile__value">{{ formatNumber(report.totals.occupancy) }}</strong>
            </div>
            <div class="stat-tile">
              <span class="stat-tile__label">Traffic </span>
              <strong class="stat-tile__value">{{ formatNumber(report.totals.traffic) }}</strong>
            </div>
            <div class="stat-tile">
              <span class="stat-tile__label">Increase </span>
              <strong
                class="stat-tile__value"
                :class="report.increase_rate >= 0 ? 'report-trend--up' : 'report-trend--down'"
              >
                {{ report.increase_rate >= 0 ? '+' : '' }}{{ report.increase_rate }}%
              </strong>
            </div>
          </div>

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Camera ID</th>
                  <th>Name</th>
                  <th class="cell-right">Entry</th>
                  <th class="cell-right">Exit</th>
                  <th class="cell-right">Occupancy</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="camera in report.cameras" :key="camera.cam_id">
                  <td class="cell-muted">{{ camera.cam_id }}</td>
                  <td class="cell-strong">{{ camera.name }}</td>
                  <td class="cell-right cell-strong">{{ formatNumber(camera.entry) }}</td>
                  <td class="cell-right cell-strong">{{ formatNumber(camera.exit) }}</td>
                  <td class="cell-right cell-strong">{{ formatNumber(camera.occupancy) }}</td>
                </tr>
                <tr v-if="!report.cameras.length">
                  <td colspan="5">
                    <div class="empty-state">No cameras configured.</div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <p class="report-sheet__footer">
            Generated at {{ formatDateTime(report.generated_at) }} · Totals are based on cumulative camera counters.
          </p>
        </div>

        <div class="field__actions no-print">
          <button class="btn btn--secondary" type="button" @click="generated = false">Back</button>
          <button class="btn btn--subtle" type="button" @click="downloadCsv">
            <i class="bi-download" aria-hidden="true" />
            Export CSV
          </button>
          <button class="btn btn--primary" type="button" @click="printReport">
            <i class="bi-printer" aria-hidden="true" />
            Print / Save PDF
          </button>
          <button class="btn btn--danger-ghost" type="button" @click="$emit('close')">Close</button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '../lib/api'
import { formatDateTime, formatNumber } from '../lib/format'

defineEmits(['close'])

const reportTypes = [
  { value: 'daily', label: 'Daily' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'monthly', label: 'Monthly' },
  { value: 'yearly', label: 'Yearly' },
  { value: 'custom', label: 'Custom' }
]

const selectedType = ref('monthly')
const customStart = ref('')
const customEnd = ref('')
const generated = ref(false)
const loading = ref(false)
const error = ref('')
const report = ref(null)

function reportUrl(format = 'json') {
  let url = `/api/v1/reports?type=${encodeURIComponent(selectedType.value)}&format=${format}`
  if (selectedType.value === 'custom') {
    if (!customStart.value || !customEnd.value) {
      throw new Error('Select a start and end date for the custom report')
    }
    const start = new Date(customStart.value)
    const end = new Date(customEnd.value)
    if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime()) || end <= start) {
      throw new Error('The report end must be after the start')
    }
    url += `&start=${encodeURIComponent(start.toISOString())}&end=${encodeURIComponent(end.toISOString())}`
  }
  return url
}

async function generate() {
  error.value = ''
  loading.value = true
  try {
    report.value = await api.get(reportUrl())
    generated.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function downloadCsv() {
  error.value = ''
  try {
    const filename = `people-counting-${selectedType.value}.csv`
    await api.download(reportUrl('csv'), filename)
  } catch (err) {
    error.value = err.message
  }
}

function printReport() {
  window.print()
}
</script>

<style scoped>
.report-types {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(90px, 1fr));
  gap: 9px;
}

.report-range {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 15px;
}

@media (max-width: 640px) {
  .report-range {
    grid-template-columns: minmax(0, 1fr);
  }
}

.report-sheet {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.report-sheet__header {
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border);
  text-align: center;
}

.report-sheet__eyebrow {
  margin: 0 0 6px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.report-sheet__title {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 19px;
  font-weight: 700;
}

.report-sheet__period {
  margin: 6px 0 0;
  color: var(--text-muted);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
}

.report-totals {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 12px;
}

.report-trend--up { color: var(--positive); }
.report-trend--down { color: var(--danger-indicator); }

.report-sheet__footer {
  margin: 0;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  color: var(--text-muted);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
}
</style>

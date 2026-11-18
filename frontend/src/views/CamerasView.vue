<template>
  <Layout>
    <div class="page">
      <header class="hero">
        <div class="hero__copy">
          <p class="hero__eyebrow">Home / Cameras</p>
          <h1>Camera feeds</h1>
          <p class="hero__summary">Live feeds, heatmaps, regional stats and latest people-counting snapshots.</p>
        </div>
        <div class="hero__meta">
          <span class="live-indicator">
            <span class="live-indicator__dot" aria-hidden="true" />
            LIVE
          </span>
          <button class="btn btn--primary" type="button" @click="openAdd">
            <i class="bi-plus-lg" aria-hidden="true" />
            Add camera
          </button>
        </div>
      </header>

      <div class="cameras-toolbar">
        <div class="cameras-toolbar__search">
          <i class="bi-search" aria-hidden="true" />
          <input
            v-model="searchQuery"
            class="cameras-toolbar__input"
            type="text"
            placeholder="Search by camera ID, name, IP or serial number"
          />
        </div>
        <span class="chip chip--neutral">{{ filteredCameras.length }} / {{ cameras.length }} configured</span>
      </div>

      <div v-if="error" class="alert alert--danger" role="alert">
        <i class="bi-exclamation-triangle" aria-hidden="true" />
        <span>{{ error }}</span>
      </div>

      <div v-if="loading && !cameras.length" class="empty-state">
        <i class="bi-arrow-repeat" aria-hidden="true" />
        <span>Loading cameras...</span>
      </div>

      <div v-else-if="!filteredCameras.length" class="panel">
        <div class="empty-state">
          <i class="bi-camera-video-off" aria-hidden="true" />
          <strong>No cameras found</strong>
          <span>Add a camera to start receiving people-counting data.</span>
        </div>
      </div>

      <div v-else class="camera-list">
        <article v-for="cam in filteredCameras" :key="cam.id" class="panel camera-card">
          <header class="camera-card__header">
            <div class="camera-card__identity">
              <span class="camera-card__name">{{ cam.name }}</span>
              <span class="chip chip--neutral">{{ cam.cam_id }}</span>
              <span class="chip" :class="statusBadgeClass(cam)">{{ cam.status }}</span>
            </div>
            <div class="camera-card__actions">
              <button class="btn btn--secondary btn--small" type="button" @click="openEdit(cam)">
                <i class="bi-pencil" aria-hidden="true" />
                Edit
              </button>
              <button
                class="btn btn--danger-ghost btn--small"
                type="button"
                title="Delete camera"
                @click="deleteCamera(cam.cam_id)"
              >
                <i class="bi-trash" aria-hidden="true" />
                Remove
              </button>
            </div>
          </header>

          <div class="camera-card__grid" :class="{ 'camera-card__grid--full': !cam.has_heatmap }">
            <div class="camera-card__stream">
              <div class="camera-card__badge">
                {{ cam.cam_id }} ({{ cam.ip }})
              </div>
              <iframe
                v-if="cam.enabled"
                :src="webrtcUrl(cam)"
                scrolling="no"
                frameborder="0"
                allowfullscreen
                class="camera-card__frame"
              ></iframe>
              <div v-else class="camera-card__offline">Camera disabled</div>
            </div>

            <div v-if="cam.has_heatmap" class="camera-card__heatmap">
              <div class="camera-card__heatmap-main relative">
                <div class="camera-card__badge camera-card__badge--amber">
                  {{ cam.name }} HEATMAP
                </div>

                <img
                  v-if="heatmapUrls[cam.cam_id]"
                  :src="heatmapUrls[cam.cam_id]"
                  alt="Heatmap"
                  class="camera-card__heatmap-image"
                  @error="onHeatmapError(cam.cam_id)"
                />
                <div v-else class="camera-card__waiting">
                  Waiting for heatmap snapshot...
                </div>

                <button
                  class="camera-card__expand"
                  type="button"
                  title="Toggle fullscreen"
                  @click="toggleFullscreen($event)"
                >
                  <i class="bi-arrows-fullscreen" aria-hidden="true" />
                  Expand
                </button>
              </div>

              <div class="camera-card__stats">
                <div class="stat-tile">
                  <span class="stat-tile__label">Entry</span>
                  <strong class="stat-tile__value">{{ cam.entry }}</strong>
                  <i class="stat-tile__icon bi-box-arrow-in-right" aria-hidden="true" />
                </div>
                <div class="stat-tile">
                  <span class="stat-tile__label">Exit</span>
                  <strong class="stat-tile__value">{{ cam.exit }}</strong>
                  <i class="stat-tile__icon bi-box-arrow-right" aria-hidden="true" />
                </div>
                <div class="stat-tile">
                  <span class="stat-tile__label">Occupancy</span>
                  <strong class="stat-tile__value">{{ cam.occupancy }}</strong>
                  <i class="stat-tile__icon bi-people" aria-hidden="true" />
                </div>
                <div class="stat-tile stat-tile--meta">
                  <span class="stat-tile__label">Last seen</span>
                  <span class="stat-tile__meta">{{ formatRelative(cam.last_seen) }}</span>
                </div>
              </div>
            </div>

            <div v-else class="camera-card__stats camera-card__stats--fill">
              <div class="stat-tile stat-tile--expanded">
                <span class="stat-tile__label">Entry</span>
                <strong class="stat-tile__value">{{ cam.entry }}</strong>
                <i class="stat-tile__icon bi-box-arrow-in-right" aria-hidden="true" />
              </div>
              <div class="stat-tile stat-tile--expanded">
                <span class="stat-tile__label">Exit</span>
                <strong class="stat-tile__value">{{ cam.exit }}</strong>
                <i class="stat-tile__icon bi-box-arrow-right" aria-hidden="true" />
              </div>
              <div class="stat-tile stat-tile--expanded">
                <span class="stat-tile__label">Occupancy</span>
                <strong class="stat-tile__value">{{ cam.occupancy }}</strong>
                <i class="stat-tile__icon bi-people" aria-hidden="true" />
              </div>
              <div class="stat-tile stat-tile--expanded stat-tile--meta">
                <span class="stat-tile__label">Last seen</span>
                <span class="stat-tile__meta">{{ formatRelative(cam.last_seen) }}</span>
              </div>
            </div>
          </div>

          <!-- Regional Counting & Dwell Analytics Section -->
          <div v-if="cam.region_count > 0" class="regional-section">
            <h4 class="regional-section__title"><i class="bi-grid-1x2" aria-hidden="true" /> Detection Regions & Dwell Analytics</h4>
            <div class="regional-grid" :style="`grid-template-columns: repeat(${cam.region_count}, minmax(0, 1fr));`">
              <div v-for="region in cam.regions" :key="region.index" class="stat-tile region-tile">
                <span class="stat-tile__label">{{ region.name }}</span>
                <div class="region-metrics">
                  <div>
                    <span class="region-sublabel">People</span>
                    <strong class="stat-tile__value">{{ region.people ?? '--' }}</strong>
                  </div>
                  <div>
                    <span class="region-sublabel">Latest Dwell</span>
                    <strong class="stat-tile__value">{{ region.dwell_seconds != null ? region.dwell_seconds + 's' : '--' }}</strong>
                  </div>
                  <div>
                    <span class="region-sublabel">Mean Dwell</span>
                    <strong class="stat-tile__value accent-text">{{ getStat(cam.cam_id, region.index).mean_dwell_seconds }}s</strong>
                  </div>
                </div>

                <!-- Percentage Distribution Breakdown -->
                <div class="dwell-distribution" v-if="getStat(cam.cam_id, region.index).total_events > 0">
                  <span class="region-sublabel mt-2">Dwell Distribution ({{ getStat(cam.cam_id, region.index).total_events }} samples)</span>
                  <div class="distribution-bars">
                    <div 
                      v-for="(pct, bracket) in getStat(cam.cam_id, region.index).distribution_percentage" 
                      :key="bracket" 
                      class="distribution-item"
                    >
                      <span class="bracket-label">{{ bracket }}:</span> <strong>{{ pct }}%</strong>
                    </div>
                  </div>
                </div>
                <div v-else class="dwell-distribution">
                  <span class="region-sublabel mt-2">No historical dwell samples yet</span>
                </div>

                <i class="stat-tile__icon bi-pie-chart" aria-hidden="true" />
              </div>
            </div>
          </div>
        </article>
      </div>
    </div>

    <CameraFormCard
      v-if="showModal"
      :camera="editingCamera"
      @close="closeModal"
      @saved="onSaved"
    />
  </Layout>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import Layout from '../components/Layout.vue'
import CameraFormCard from '../components/CameraFormCard.vue'
import { api } from '../lib/api'
import { formatRelative } from '../lib/format'

const cameras = ref([])
const regionStatsMap = reactive({}) // Stores analytics stats keyed by "camId_regionIndex"
const searchQuery = ref('')
const showModal = ref(false)
const editingCamera = ref(null)
const heatmapUrls = reactive({})
const error = ref('')
const loading = ref(false)
let refreshTimer = null

const filteredCameras = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  if (!query) return cameras.value
  return cameras.value.filter((camera) =>
    [camera.cam_id, camera.name, camera.ip, camera.device_sn, camera.mac_address]
      .filter(Boolean)
      .some((value) => String(value).toLowerCase().includes(query))
  )
})

const webrtcBase = computed(() => {
  const configured = import.meta.env.VITE_MEDIAMTX_WEBRTC_URL
  if (configured) return configured.replace(/\/+$/, '')
  return `${window.location.origin}/webrtc`
})

function webrtcUrl(camera) {
  return `${webrtcBase.value}/${encodeURIComponent(camera.cam_id)}/`
}

function statusBadgeClass(camera) {
  if (camera.status === 'online') return 'chip--teal'
  if (camera.status === 'offline') return 'chip--red'
  return 'chip--neutral'
}

function getStat(camId, regionIndex) {
  const key = `${camId}_${regionIndex}`
  return regionStatsMap[key] || {
    mean_dwell_seconds: 0.0,
    total_events: 0,
    distribution_percentage: { "< 15s": 0, "15s - 45s": 0, "45s - 90s": 0, "> 90s": 0 }
  }
}

async function fetchRegionStatsForCameras() {
  for (const cam of cameras.value) {
    if (cam.region_count > 0) {
      for (let i = 1; i <= cam.region_count; i++) {
        try {
          const stats = await api.get(`/api/v1/cameras/${encodeURIComponent(cam.cam_id)}/regions/${i}/stats?range=24h`)
          regionStatsMap[`${cam.cam_id}_${i}`] = stats
        } catch (err) {
          // Keep default empty values on transient error
        }
      }
    }
  }
}

function openAdd() {
  editingCamera.value = null
  showModal.value = true
}

function openEdit(camera) {
  editingCamera.value = camera
  showModal.value = true
}

function closeModal() {
  showModal.value = false
  editingCamera.value = null
}

function onSaved() {
  fetchCameras()
}

function onHeatmapError(camId) {
  if (heatmapUrls[camId]) {
    URL.revokeObjectURL(heatmapUrls[camId])
    delete heatmapUrls[camId]
  }
}

async function refreshHeatmaps() {
  const targets = cameras.value.filter((camera) => camera.has_heatmap)
  await Promise.allSettled(
    targets.map(async (camera) => {
      try {
        const blob = await api.blob(
          `/api/v1/heatmap/${encodeURIComponent(camera.cam_id)}/latest?t=${Date.now()}`
        )
        if (blob) {
          if (heatmapUrls[camera.cam_id]) {
            URL.revokeObjectURL(heatmapUrls[camera.cam_id])
          }
          heatmapUrls[camera.cam_id] = URL.createObjectURL(blob)
        }
      } catch (err) {
        // Keep previous image on transient failure
      }
    })
  )

  for (const key of Object.keys(heatmapUrls)) {
    if (!cameras.value.some((camera) => camera.cam_id === key)) {
      URL.revokeObjectURL(heatmapUrls[key])
      delete heatmapUrls[key]
    }
  }
}

async function fetchCameras() {
  loading.value = true
  try {
    cameras.value = await api.get('/api/v1/cameras')
    await refreshHeatmaps()
    await fetchRegionStatsForCameras()
    error.value = ''
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function deleteCamera(camId) {
  if (!window.confirm(`Delete camera ${camId}? This also removes its MediaMTX path.`)) return
  try {
    await api.delete(`/api/v1/cameras/${encodeURIComponent(camId)}`)
    await fetchCameras()
  } catch (err) {
    error.value = err.message
  }
}

function toggleFullscreen(event) {
  const container = event.currentTarget.closest('.relative')
  if (!container) return

  if (!document.fullscreenElement) {
    if (container.requestFullscreen) container.requestFullscreen()
    else if (container.webkitRequestFullscreen) container.webkitRequestFullscreen()
  } else if (document.exitFullscreen) {
    document.exitFullscreen()
  }
}

onMounted(() => {
  fetchCameras()
  refreshTimer = setInterval(() => {
    fetchCameras()
  }, 10000)
})

onUnmounted(() => {
  if (refreshTimer) clearInterval(refreshTimer)
  for (const key of Object.keys(heatmapUrls)) {
    URL.revokeObjectURL(heatmapUrls[key])
  }
})
</script>

<style scoped>
.cameras-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 12px 18px;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.cameras-toolbar__search {
  display: flex;
  align-items: center;
  gap: 9px;
  flex: 1 1 320px;
  max-width: 560px;
  padding: 0 12px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  color: var(--text-subtle);
}

.cameras-toolbar__search i {
  font-size: 14px;
}

.cameras-toolbar__input {
  width: 100%;
  height: 38px;
  background: transparent;
  border: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  outline: none;
}

.cameras-toolbar__input::placeholder {
  color: var(--text-subtle);
}

.camera-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.camera-card {
  gap: 12px;
  padding: 14px 16px;
}

.camera-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border);
}

.camera-card__identity {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.camera-card__name {
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 15px;
  font-weight: 700;
}

.camera-card__actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.camera-card__grid {
  display: grid;
  grid-template-columns: minmax(0, 5fr) minmax(0, 7fr);
  gap: 12px;
  align-items: stretch;
}

@media (max-width: 1100px) {
  .camera-card__grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.camera-card__stream {
  position: relative;
  width: 100%;
  min-width: 0;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  background-color: #000000;
  border: 1px solid var(--border);
  border-radius: 8px;
}

.camera-card__frame {
  width: 100%;
  height: 100%;
  border: 0;
}

.camera-card__badge {
  position: absolute;
  top: 8px;
  left: 8px;
  z-index: 10;
  padding: 2px 6px;
  background-color: var(--surface-map-control);
  border: 1px solid var(--border);
  border-radius: 5px;
  color: var(--accent-text);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 9px;
}

.camera-card__badge--amber {
  color: var(--warning);
}

.camera-card__offline {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
}

.camera-card__heatmap {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 160px);
  gap: 12px;
  align-items: stretch;
  min-width: 0;
}

@media (max-width: 800px) {
  .camera-card__heatmap {
    grid-template-columns: minmax(0, 1fr);
  }
}

.camera-card__heatmap-main {
  position: relative;
  width: 100%;
  min-width: 0;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  background-color: #000000;
  border: 1px solid var(--border);
  border-radius: 8px;
}

.camera-card__heatmap-image {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.camera-card__waiting {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-subtle);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
}

.camera-card__expand {
  position: absolute;
  right: 8px;
  bottom: 8px;
  z-index: 10;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 8px;
  background-color: var(--surface-map-control);
  border: 1px solid var(--border);
  border-radius: 5px;
  color: var(--text-soft);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
}

.camera-card__expand:hover {
  background-color: var(--surface-hover);
  color: var(--text);
}

.camera-card__stats {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.camera-card__stats--fill {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  grid-template-rows: repeat(2, minmax(0, 1fr));
  gap: 8px;
  height: 100%;
  min-width: 0;
}

@media (max-width: 800px) {
  .camera-card__stats--fill {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto;
  }
}

.stat-tile {
  position: relative;
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
  min-width: 0;
  padding: 9px 11px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
  border: 1px solid var(--border);
  border-radius: 7px;
}

.stat-tile--expanded {
  padding: 14px 16px;
  gap: 6px;
}

.stat-tile--expanded .stat-tile__label {
  font-size: 10px;
  letter-spacing: 0.08em;
}

.stat-tile--expanded .stat-tile__value {
  font-size: 32px;
}

.stat-tile--expanded .stat-tile__icon {
  top: 14px;
  right: 14px;
  font-size: 20px;
}

.stat-tile--expanded .stat-tile__meta {
  font-size: 13px;
}

.stat-tile__label {
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.stat-tile__value {
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 22px;
  font-weight: 700;
  line-height: 1;
}

.accent-text {
  color: var(--accent-text, #38bdf8);
}

.stat-tile__icon {
  position: absolute;
  top: 9px;
  right: 10px;
  color: var(--accent-text);
  font-size: 14px;
}

.stat-tile--meta {
  justify-content: center;
}

.stat-tile__meta {
  color: var(--text-soft);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  overflow-wrap: anywhere;
}

.regional-section {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--border);
}

.regional-section__title {
  color: var(--text-soft);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  font-weight: 700;
  margin-bottom: 8px;
}

.regional-grid {
  display: grid;
  gap: 8px;
}

.region-tile {
  padding: 12px;
}

.region-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-top: 6px;
}

@media (max-width: 700px) {
  .region-metrics {
    grid-template-columns: minmax(0, 1fr);
  }
}

.region-sublabel {
  display: block;
  color: var(--text-muted);
  font-size: 8px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 2px;
}

.dwell-distribution {
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid var(--border);
}

.distribution-bars {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
}

.distribution-item {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 3px 6px;
  font-size: 11px;
  font-family: 'Space Grotesk', sans-serif;
}

.bracket-label {
  color: var(--text-subtle);
}

.mt-2 {
  margin-top: 6px;
}
</style>

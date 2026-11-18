<template>
  <div class="modal-overlay">
    <section class="modal modal--wide">
      <header class="modal__header">
        <h3 class="modal__title">{{ isEdit ? 'Edit camera' : 'Add a new camera' }}</h3>
        <button class="modal__close" type="button" aria-label="Close" @click="$emit('close')">
          <i class="bi-x-lg" aria-hidden="true" />
        </button>
      </header>

      <form class="modal__body" @submit.prevent="submit">
        <div v-if="error" class="alert alert--danger" role="alert">
          <i class="bi-exclamation-triangle" aria-hidden="true" />
          <span>{{ error }}</span>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field__label" for="camera-cam-id">Camera ID / stream path</label>
            <input
              id="camera-cam-id"
              v-model="form.cam_id"
              :disabled="isEdit"
              class="field__control"
              type="text"
              placeholder="cam-01"
            />
          </div>
          <div class="field">
            <label class="field__label" for="camera-name">Camera name</label>
            <input
              id="camera-name"
              v-model="form.name"
              class="field__control"
              type="text"
              placeholder="FRONT-CAM"
            />
          </div>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field__label" for="camera-ip">Camera IP address</label>
            <input
              id="camera-ip"
              v-model="form.ip"
              class="field__control"
              type="text"
              required
              placeholder="192.168.0.105"
            />
          </div>
          <div class="field">
            <label class="field__label" for="camera-port">RTSP port</label>
            <input
              id="camera-port"
              v-model.number="form.rtsp_port"
              class="field__control"
              type="number"
              min="1"
              max="65535"
            />
          </div>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field__label" for="camera-sn">Device serial number</label>
            <input
              id="camera-sn"
              v-model="form.device_sn"
              class="field__control"
              type="text"
              placeholder="Milesight serial / SN"
            />
            <p class="field__hint">Used to link incoming camera data to this camera.</p>
          </div>
          <div class="field">
            <label class="field__label" for="camera-mac">MAC address</label>
            <input
              id="camera-mac"
              v-model="form.mac_address"
              class="field__control"
              type="text"
              placeholder="aa:bb:cc:dd:ee:ff"
            />
          </div>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field__label" for="camera-capacity">Max occupancy capacity</label>
            <input
              id="camera-capacity"
              v-model.number="form.capacity"
              class="field__control"
              type="number"
              min="0"
              placeholder="0 = not configured"
            />
            <p class="field__hint">Used for the occupancy percentage alert. 0 disables it.</p>
          </div>
          <div class="field">
            <label class="field__label" for="camera-region-count">Active regions count (0 - 4)</label>
            <select id="camera-region-count" v-model.number="form.region_count" class="field__control">
              <option :value="0">0 - Disabled</option>
              <option :value="1">1 Region</option>
              <option :value="2">2 Regions</option>
              <option :value="3">3 Regions</option>
              <option :value="4">4 Regions</option>
            </select>
          </div>
        </div>

        <!-- Dynamic region name inputs -->
        <div v-if="form.region_count > 0" class="field">
          <span class="field__label">Region Names</span>
          <div class="form-grid">
            <div v-for="index in form.region_count" :key="index" class="field">
              <label class="field__label" :for="`region-name-${index}`">Region {{ index }} Name</label>
              <input
                :id="`region-name-${index}`"
                v-model="form.region_names[index - 1]"
                class="field__control"
                type="text"
                :placeholder="`Region ${index}`"
              />
            </div>
          </div>
        </div>

        <div class="field">
          <span class="field__label">Features</span>
          <div class="feature-row">
            <button
              class="toggle-btn"
              :class="{ 'toggle-btn--active': form.has_heatmap }"
              type="button"
              @click="form.has_heatmap = !form.has_heatmap"
            >
              <i class="bi-map" aria-hidden="true" />
              Heatmap
            </button>
            <button
              class="toggle-btn"
              :class="{ 'toggle-btn--active': form.enabled }"
              type="button"
              @click="form.enabled = !form.enabled"
            >
              <i :class="form.enabled ? 'bi-broadcast' : 'bi-slash-circle'" aria-hidden="true" />
              {{ form.enabled ? 'Enabled' : 'Disabled' }}
            </button>
          </div>
        </div>

        <div class="field__actions">
          <button class="btn btn--secondary" type="button" @click="$emit('close')">Cancel</button>
          <button class="btn btn--primary" type="submit" :disabled="loading">
            {{ loading ? 'Saving...' : isEdit ? 'Save changes' : 'Add camera' }}
          </button>
        </div>
      </form>
    </section>
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { api } from '../lib/api'

const props = defineProps({
  camera: { type: Object, default: null }
})
const emit = defineEmits(['close', 'saved'])

const isEdit = computed(() => Boolean(props.camera))
const loading = ref(false)
const error = ref('')

const form = reactive({
  cam_id: props.camera?.cam_id || '',
  name: props.camera?.name || '',
  ip: props.camera?.ip || '',
  device_sn: props.camera?.device_sn || '',
  mac_address: props.camera?.mac_address || '',
  rtsp_port: props.camera?.rtsp_port || 554,
  capacity: props.camera?.capacity || 0,
  has_heatmap: props.camera?.has_heatmap ?? true,
  enabled: props.camera?.enabled ?? true,
  region_count: props.camera?.region_count || 0,
  region_names: props.camera?.region_names ? [...props.camera.region_names] : ['', '', '', '']
})

watch(() => form.region_count, (newCount) => {
  while (form.region_names.length < newCount) {
    form.region_names.push('')
  }
  while (form.region_names.length > newCount) {
    form.region_names.pop()
  }
})

async function submit() {
  error.value = ''
  loading.value = true
  const payload = {
    cam_id: form.cam_id.trim(),
    name: form.name.trim(),
    ip: form.ip.trim(),
    device_sn: form.device_sn.trim() || null,
    mac_address: form.mac_address.trim() || null,
    rtsp_port: Number(form.rtsp_port) || 554,
    capacity: Number(form.capacity) || 0,
    has_heatmap: Boolean(form.has_heatmap),
    enabled: Boolean(form.enabled),
    region_count: Number(form.region_count) || 0,
    region_1_name: form.region_count >= 1 ? (form.region_names[0] || null) : null,
    region_2_name: form.region_count >= 2 ? (form.region_names[1] || null) : null,
    region_3_name: form.region_count >= 3 ? (form.region_names[2] || null) : null,
    region_4_name: form.region_count >= 4 ? (form.region_names[3] || null) : null,
  }

  try {
    const data = isEdit.value
      ? await api.put(`/api/v1/cameras/${props.camera.cam_id}`, payload)
      : await api.post('/api/v1/cameras', payload)

    if (data?.warning) {
      window.alert(data.warning)
    }
    emit('saved')
    emit('close')
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 15px;
}

.form-grid--single {
  grid-template-columns: minmax(0, 1fr);
}

@media (max-width: 640px) {
  .form-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.feature-row {
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
}
</style>

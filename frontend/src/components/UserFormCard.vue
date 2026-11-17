<template>
  <div class="modal-overlay">
    <section class="modal">
      <header class="modal__header">
        <h3 class="modal__title">{{ isEdit ? 'Edit user' : 'Add user' }}</h3>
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
            <label class="field__label" for="user-username">Username</label>
            <input
              id="user-username"
              v-model="form.username"
              class="field__control"
              type="text"
              required
            />
          </div>
          <div class="field">
            <label class="field__label" for="user-role">Role</label>
            <select id="user-role" v-model="form.role" class="field__control">
              <option value="USER">USER</option>
              <option value="ADMINISTRATOR">ADMINISTRATOR</option>
            </select>
          </div>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field__label" for="user-first-name">First name</label>
            <input id="user-first-name" v-model="form.first_name" class="field__control" type="text" />
          </div>
          <div class="field">
            <label class="field__label" for="user-last-name">Last name</label>
            <input id="user-last-name" v-model="form.last_name" class="field__control" type="text" />
          </div>
        </div>

        <div class="field">
          <label class="field__label" for="user-email">Email</label>
          <input id="user-email" v-model="form.email" class="field__control" type="email" />
        </div>

        <div class="field">
          <label class="field__label" for="user-password">
            {{ isEdit ? 'New password (leave blank to keep current)' : 'Password' }}
          </label>
          <input
            id="user-password"
            v-model="form.password"
            class="field__control"
            type="password"
            :required="!isEdit"
            minlength="8"
          />
        </div>

        <div class="field">
          <span class="field__label">Account status</span>
          <div class="feature-row">
            <button
              class="toggle-btn"
              :class="{ 'toggle-btn--active': form.active }"
              type="button"
              @click="form.active = !form.active"
            >
              <i :class="form.active ? 'bi-check-circle' : 'bi-slash-circle'" aria-hidden="true" />
              {{ form.active ? 'Active' : 'Disabled' }}
            </button>
          </div>
        </div>

        <div class="field__actions">
          <button class="btn btn--secondary" type="button" @click="$emit('close')">Cancel</button>
          <button class="btn btn--primary" type="submit" :disabled="loading">
            {{ loading ? 'Saving...' : isEdit ? 'Save changes' : 'Add user' }}
          </button>
        </div>
      </form>
    </section>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { api } from '../lib/api'

const props = defineProps({
  user: { type: Object, default: null }
})
const emit = defineEmits(['close', 'saved'])

const isEdit = computed(() => Boolean(props.user))
const loading = ref(false)
const error = ref('')

const form = reactive({
  username: props.user?.username || '',
  first_name: props.user?.first_name === '—' ? '' : props.user?.first_name || '',
  last_name: props.user?.last_name === '—' ? '' : props.user?.last_name || '',
  email: props.user?.email === '—' ? '' : props.user?.email || '',
  role: props.user?.role || 'USER',
  password: '',
  active: props.user?.active ?? true
})

async function submit() {
  error.value = ''
  loading.value = true

  const payload = {
    username: form.username.trim(),
    first_name: form.first_name.trim() || '—',
    last_name: form.last_name.trim() || '—',
    email: form.email.trim() || '—',
    role: form.role,
    active: Boolean(form.active)
  }
  if (form.password) payload.password = form.password

  try {
    if (isEdit.value) {
      await api.put(`/api/v1/users/${props.user.id}`, payload)
    } else {
      await api.post('/api/v1/users', payload)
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

<template>
  <div class="modal-overlay">
    <section class="modal modal--narrow">
      <header class="modal__header">
        <h3 class="modal__title">Change password</h3>
        <button class="modal__close" type="button" aria-label="Close" @click="$emit('close')">
          <i class="bi-x-lg" aria-hidden="true" />
        </button>
      </header>

      <form class="modal__body" @submit.prevent="submit">
        <div v-if="error" class="alert alert--danger" role="alert">
          <i class="bi-exclamation-triangle" aria-hidden="true" />
          <span>{{ error }}</span>
        </div>
        <div v-if="success" class="alert alert--success" role="status">
          <i class="bi-check-circle" aria-hidden="true" />
          <span>{{ success }}</span>
        </div>

        <div class="field">
          <label class="field__label" for="password-current">Current password</label>
          <input
            id="password-current"
            v-model="currentPassword"
            class="field__control"
            type="password"
            required
          />
        </div>
        <div class="field">
          <label class="field__label" for="password-new">New password</label>
          <input
            id="password-new"
            v-model="newPassword"
            class="field__control"
            type="password"
            required
            minlength="8"
          />
        </div>
        <div class="field">
          <label class="field__label" for="password-confirm">Confirm new password</label>
          <input
            id="password-confirm"
            v-model="confirmPassword"
            class="field__control"
            type="password"
            required
            minlength="8"
          />
        </div>

        <div class="field__actions">
          <button class="btn btn--secondary" type="button" @click="$emit('close')">Cancel</button>
          <button class="btn btn--primary" type="submit" :disabled="loading">
            {{ loading ? 'Saving...' : 'Update password' }}
          </button>
        </div>
      </form>
    </section>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '../lib/api'

defineEmits(['close'])

const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const error = ref('')
const success = ref('')
const loading = ref(false)

async function submit() {
  error.value = ''
  success.value = ''
  if (newPassword.value !== confirmPassword.value) {
    error.value = 'New passwords do not match'
    return
  }
  loading.value = true
  try {
    await api.post('/api/v1/change-password', {
      current_password: currentPassword.value,
      new_password: newPassword.value
    })
    success.value = 'Password updated successfully'
    currentPassword.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
</script>

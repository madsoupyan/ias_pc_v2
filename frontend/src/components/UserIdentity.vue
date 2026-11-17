<script setup>
import { computed } from 'vue'
import { getStoredUser } from '../lib/auth'

const props = defineProps({
  role: { type: String, default: '' },
})

const displayName = computed(() => {
  const user = getStoredUser()

  return (user?.username || '').toString().trim() || '—'
})
</script>

<template>
  <div
    v-if="displayName"
    class="user-identity"
    :title="`Signed in as ${displayName}`"
  >
    <i class="bi-person-circle user-identity__icon" aria-hidden="true" />
    <span class="user-identity__name">{{ displayName }}</span>
    <span v-if="role" class="user-identity__role">{{ role }}</span>
  </div>
</template>

<style scoped>
.user-identity {
  min-width: 0;
  max-width: min(34vw, 260px);
  height: 36px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 0 10px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
}

.user-identity__icon {
  flex: 0 0 auto;
  color: var(--accent-text);
  font-size: 16px;
}

.user-identity__name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-identity__role {
  flex: 0 0 auto;
  padding-left: 8px;
  border-left: 1px solid var(--border);
  color: var(--text-muted);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
}
</style>

<script setup>
import UserIdentity from './UserIdentity.vue'

defineProps({
  title: { type: String, default: 'Home' },
  environment: { type: String, default: '' },
  clock: { type: String, default: '' },
  roleLabel: { type: String, default: '' },
})
</script>

<template>
  <div class="breadcrumb">
    <span class="breadcrumb__text">{{ title }}</span>
    <div class="breadcrumb__actions">
      <span v-if="environment" class="chip chip--neutral breadcrumb__environment">{{ environment }}</span>
      <span v-if="clock" class="live-indicator breadcrumb__live">
        <span class="live-indicator__dot" aria-hidden="true" />
        LIVE · {{ clock }}
      </span>
      <UserIdentity :role="roleLabel" />
    </div>
  </div>
</template>

<style scoped>
.breadcrumb {
  width: 100%;
  min-height: 50px;
  display: flex;
  flex-direction: row;
  justify-content: flex-start;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  box-sizing: border-box;
  position: relative;
}

.breadcrumb__text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 16px;
  color: var(--text-dim);
}

.breadcrumb__actions {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}

.breadcrumb__environment {
  flex: 0 0 auto;
  min-height: 24px;
}

.breadcrumb__live {
  flex: 0 0 auto;
  font-size: 11px;
}

@media (max-width: 767px) {
  .breadcrumb__live {
    display: none;
  }
}
</style>

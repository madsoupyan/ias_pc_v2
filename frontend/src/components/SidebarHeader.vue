<script setup>
import iasLogo from '../assets/ias_logo.svg'

defineProps({
  collapsed: { type: Boolean, default: false },
  siteName: { type: String, default: 'Integrated Automation System' },
})
</script>

<template>
  <div class="sidebar-header" :class="{ 'sidebar-header--collapsed': collapsed }">
    <img class="sidebar-header__logo" :src="iasLogo" alt="IAS logo" />
    <div v-if="!collapsed" class="sidebar-header__copy">
      <span class="sidebar-header__title">{{ siteName }}</span>
      <span class="sidebar-header__subtitle">People counting</span>
    </div>
  </div>
</template>

<style scoped>
.sidebar-header {
  width: 100%;
  height: 62px;
  display: flex;
  flex-direction: row;
  justify-content: center;
  align-items: center;
  padding: 0 20px;
  gap: 10px;
  box-sizing: border-box;
}

.sidebar-header--collapsed {
  gap: 0;
  padding: 0;
}

.sidebar-header__logo {
  height: 100%;
  width: auto;
}

.sidebar-header--collapsed .sidebar-header__logo {
  width: 44px;
  height: 44px;
}

.sidebar-header__copy {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.sidebar-header__title {
  overflow: hidden;
  font-family: 'Space Grotesk', sans-serif;
  font-weight: 700;
  font-size: 0.9rem;
  line-height: 1;
  color: inherit;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-header__subtitle {
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  line-height: 1;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.08em;
}
</style>

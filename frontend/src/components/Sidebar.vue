<script setup>
import { useRoute } from 'vue-router'
import NavItem from './NavItem.vue'
import ThemeToggle from './ThemeToggle.vue'
import BuildBadge from './BuildBadge.vue'

defineProps({
  collapsed: { type: Boolean, default: false },
  navItems: { type: Array, default: () => [] },
  health: { type: Object, default: null },
  statusLabel: { type: String, default: 'Connecting...' },
  statusTone: { type: String, default: '' },
  version: { type: String, default: '1.1.0' },
})

const emit = defineEmits(['toggle-collapse', 'change-password', 'logout'])

const route = useRoute()
</script>

<template>
  <div class="sidebar" :class="{ 'sidebar--collapsed': collapsed }">
    <slot />
    <NavItem
      v-for="item in navItems"
      :key="item.to"
      :icon="item.icon"
      :label="item.label"
      :to="item.to"
      :active="route.path === item.to"
      :collapsed="collapsed"
    />
    <div class="sidebar-spacer-2"></div>
    <div
      class="sidebar-status"
      :class="{ 'sidebar-status--collapsed': collapsed }"
      :title="collapsed ? `System status: ${statusLabel}` : undefined"
    >
      <template v-if="!collapsed">
        <span class="sidebar-status__label">System status</span>
        <span
          class="sidebar-status__value"
          :class="statusTone ? `sidebar-status__value--${statusTone}` : 'sidebar-status__value--unknown'"
        >
          <span class="status-dot" :class="statusTone ? `status-dot--${statusTone}` : ''" aria-hidden="true" />
          {{ statusLabel }}
        </span>
        <span v-if="health" class="sidebar-status__meta">
          {{ health.cameras.online }}/{{ health.cameras.total }} cameras online
        </span>
        <span class="sidebar-status__meta">IAS PC v{{ version }}</span>
      </template>
      <span v-else class="status-dot" :class="statusTone ? `status-dot--${statusTone}` : ''" aria-hidden="true" />
    </div>
    <button
      class="sidebar-toggle"
      type="button"
      :aria-expanded="!collapsed"
      :aria-label="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
      :title="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
      @click="emit('toggle-collapse')"
    >
      <i
        class="sidebar-toggle__icon"
        :class="collapsed ? 'bi-chevron-right' : 'bi-chevron-left'"
        aria-hidden="true"
      />
      <span v-if="!collapsed" class="sidebar-toggle__label">Collapse</span>
    </button>
    <ThemeToggle :collapsed="collapsed" />
    <NavItem
      icon="bi-shield-lock"
      label="Change password"
      :collapsed="collapsed"
      :action="true"
      @click="emit('change-password')"
    />
    <NavItem
      icon="bi-box-arrow-right"
      label="Sign out"
      :collapsed="collapsed"
      :action="true"
      @click="emit('logout')"
    />
    <BuildBadge :collapsed="collapsed" :label="`PC ${version}`" short-label="PC" />
  </div>
</template>

<style scoped>
.sidebar {
  width: 100%;
  height: 100%;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  align-items: flex-start;
  gap: 8px;
  padding: 16px 8px;
  box-sizing: border-box;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 0 10px 10px 0;
  overflow: hidden;
}

.sidebar-spacer-2 {
  flex: 1;
  width: 100%;
}

.sidebar-status {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
  border: 1px solid var(--border);
  border-radius: 8px;
}

.sidebar-status--collapsed {
  align-items: center;
  padding: 12px 0;
}

.sidebar-status__label {
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.sidebar-status__value {
  display: flex;
  align-items: center;
  gap: 7px;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  font-weight: 700;
}

.sidebar-status__value--ok { color: var(--positive); }
.sidebar-status__value--degraded { color: var(--warning); }
.sidebar-status__value--down { color: var(--danger-indicator); }

.sidebar-status__meta {
  color: var(--text-subtle);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
}

.sidebar-toggle {
  width: 100%;
  min-height: 44px;
  display: flex;
  justify-content: flex-start;
  align-items: center;
  gap: 10px;
  padding: 0 24px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--text);
  cursor: pointer;
}

.sidebar--collapsed .sidebar-toggle {
  justify-content: center;
  gap: 0;
  padding: 0;
}

.sidebar-toggle:hover {
  background-color: var(--surface-hover);
}

.sidebar-toggle:focus-visible {
  outline: 2px solid var(--focus-ring);
  outline-offset: 2px;
}

.sidebar-toggle__icon {
  font-size: 18px;
  line-height: 1;
}

.sidebar-toggle__label {
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  color: var(--text);
  white-space: nowrap;
}

@media (max-width: 767px) {
  .sidebar {
    border-radius: 0 10px 10px 0;
  }
}
</style>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  collapsed: { type: Boolean, default: false },
  label: { type: String, default: 'PC DEV BUILD' },
  shortLabel: { type: String, default: 'PC' },
})

const displayLabel = computed(() => (props.collapsed ? props.shortLabel : props.label))
</script>

<template>
  <div
    class="build-badge"
    :class="{ 'build-badge--collapsed': collapsed }"
    :title="collapsed ? label : undefined"
  >
    <span class="build-badge__label">{{ displayLabel }}</span>
  </div>
</template>

<style scoped>
.build-badge {
  width: 100%;
  min-height: 44px;
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 0 24px;
  box-sizing: border-box;
  border-radius: 8px;
  background-color: #ffd45e;
}

.build-badge--collapsed {
  padding: 0;
}

.build-badge__label {
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  font-weight: 700;
  color: #000000;
  white-space: nowrap;
}
</style>

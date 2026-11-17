<template>
  <main class="content-area">
    <BreadcrumbBar
      :title="title"
      :environment="environment"
      :clock="clock"
      :role-label="roleLabel"
    />
    <ContentMain>
      <slot />
    </ContentMain>
  </main>
</template>

<script setup>
import BreadcrumbBar from './BreadcrumbBar.vue'
import ContentMain from './ContentMain.vue'

defineProps({
  title: { type: String, default: 'Home' },
  environment: { type: String, default: '' },
  clock: { type: String, default: '' },
  roleLabel: { type: String, default: '' },
})
</script>

<style scoped>
.content-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  align-items: flex-start;
  min-height: 0;
  min-width: 0;
  padding: 0 20px 20px 20px;
}

@media (max-width: 767px) {
  .content-area {
    padding: 0 10px 10px 10px;
  }
}
</style>

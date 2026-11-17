<template>
  <div class="base-screen">
    <SidebarLayout :collapsed="sidebarCollapsed">
      <Sidebar
        :collapsed="sidebarCollapsed"
        :nav-items="navItems"
        :health="health"
        :status-label="statusLabel"
        :status-tone="statusTone"
        :version="version"
        @toggle-collapse="toggleSidebar"
        @change-password="showPasswordModal = true"
        @logout="logout"
      >
        <SidebarHeader :collapsed="sidebarCollapsed" :site-name="siteName" />
      </Sidebar>
    </SidebarLayout>

    <ContentLayout
      :title="pageTitle"
      :environment="environment"
      :clock="clock"
      :role-label="roleLabel"
    >
      <slot />
    </ContentLayout>

    <ChangePasswordCard v-if="showPasswordModal" @close="showPasswordModal = false" />
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../lib/api'
import { clearSession, getStoredUser, isAdmin } from '../lib/auth'
import { formatClockUTC } from '../lib/format'
import { initTheme } from '../lib/theme'
import ChangePasswordCard from './ChangePasswordCard.vue'
import Sidebar from './Sidebar.vue'
import SidebarHeader from './SidebarHeader.vue'
import SidebarLayout from './SidebarLayout.vue'
import ContentLayout from './ContentLayout.vue'

const route = useRoute()
const router = useRouter()
const user = ref(getStoredUser())
const clock = ref(formatClockUTC())
const health = ref(null)
const settings = ref({ site_name: 'Integrated Automation System' })
const showPasswordModal = ref(false)

const mobileMediaQuery = '(max-width: 767px)'
const sidebarCollapsed = ref(
  typeof window !== 'undefined' && window.matchMedia(mobileMediaQuery).matches
)

let sidebarMediaQuery = null
let clockTimer = null
let healthTimer = null

const admin = computed(() => isAdmin())
const environment = import.meta.env.MODE === 'production' ? 'PRODUCTION' : 'DEVELOPMENT'
const version = computed(() => health.value?.version || '1.1.0')
const siteName = computed(() => settings.value.site_name || 'Integrated Automation System')
const roleLabel = computed(() =>
  user.value?.role === 'ADMINISTRATOR' ? 'ADMINISTRATOR' : 'VIEWER'
)
const pageTitle = computed(() => (route.meta.title ? `Home / ${route.meta.title}` : 'Home'))

const navItems = computed(() => {
  const items = [
    { to: '/dashboard', label: 'Dashboard', icon: 'bi-grid-1x2' },
    { to: '/cameras', label: 'Cameras', icon: 'bi-camera-video' }
  ]
  if (admin.value) {
    items.push({ to: '/users', label: 'Users', icon: 'bi-people' })
    items.push({ to: '/settings', label: 'Settings', icon: 'bi-gear' })
  }
  return items
})

const statusLabel = computed(() => {
  if (!health.value) return 'Connecting...'
  if (health.value.status === 'ok') return 'All systems nominal'
  if (health.value.status === 'degraded') return 'Degraded service'
  return 'Attention required'
})

const statusTone = computed(() => {
  if (!health.value) return ''
  if (health.value.status === 'ok') return 'ok'
  if (health.value.status === 'degraded') return 'degraded'
  return 'down'
})

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
}

function syncSidebarToViewport(event) {
  sidebarCollapsed.value = event.matches
}

async function fetchHealth() {
  try {
    health.value = await api.get('/api/v1/health')
  } catch (error) {
    health.value = null
  }
}

async function fetchSettings() {
  try {
    settings.value = await api.get('/api/v1/settings')
  } catch (error) {
    // Keep the default site name when settings are unavailable.
  }
}

function logout() {
  clearSession()
  router.push('/login')
}

onMounted(() => {
  initTheme()
  fetchHealth()
  fetchSettings()
  sidebarMediaQuery = window.matchMedia(mobileMediaQuery)
  sidebarMediaQuery.addEventListener('change', syncSidebarToViewport)
  clockTimer = setInterval(() => {
    clock.value = formatClockUTC()
  }, 1000)
  healthTimer = setInterval(fetchHealth, 30000)
})

onBeforeUnmount(() => {
  if (clockTimer) clearInterval(clockTimer)
  if (healthTimer) clearInterval(healthTimer)
  sidebarMediaQuery?.removeEventListener('change', syncSidebarToViewport)
})
</script>

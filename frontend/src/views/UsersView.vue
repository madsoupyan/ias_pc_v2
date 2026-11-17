<template>
  <Layout>
    <div class="page">
      <header class="hero">
        <div class="hero__copy">
          <p class="hero__eyebrow">Home / Users</p>
          <h1>Users</h1>
          <p class="hero__summary">Manage application accounts, roles and access.</p>
        </div>
        <div class="hero__meta">
          <button class="btn btn--primary" type="button" @click="openAdd">
            <i class="bi-person-plus" aria-hidden="true" />
            Add user
          </button>
        </div>
      </header>

      <div v-if="error" class="alert alert--danger" role="alert">
        <i class="bi-exclamation-triangle" aria-hidden="true" />
        <span>{{ error }}</span>
      </div>

      <article class="panel">
        <header class="panel__header panel__header--bordered">
          <span class="panel__title-text">Application accounts</span>
          <span class="chip chip--teal">
            <span class="status-dot status-dot--ok" aria-hidden="true" />
            DIRECTORY ONLINE
          </span>
        </header>

        <div class="panel__body">
          <div class="users-toolbar">
            <input
              v-model="searchQuery"
              class="field__control users-toolbar__search"
              type="text"
              placeholder="Username, name, or email"
              @keyup.enter="fetchUsers"
            />
            <button class="btn btn--primary" type="button" @click="fetchUsers">
              <i class="bi-search" aria-hidden="true" />
              Search
            </button>
            <button class="btn btn--secondary" type="button" @click="clearSearch">Clear</button>
          </div>

          <div v-if="loading && !users.length" class="empty-state">
            <i class="bi-arrow-repeat" aria-hidden="true" />
            <span>Loading users...</span>
          </div>

          <div v-else class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Auth mode</th>
                  <th>Status</th>
                  <th class="cell-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="user in users" :key="user.id">
                  <td>
                    <div class="users-identity">
                      <span class="avatar">{{ user.username.slice(0, 2).toUpperCase() }}</span>
                      <span class="cell-strong">{{ user.username }}</span>
                    </div>
                  </td>
                  <td class="cell-muted">
                    {{ [user.first_name, user.last_name].filter((part) => part && part !== '—').join(' ') || '—' }}
                  </td>
                  <td class="cell-muted">{{ user.email }}</td>
                  <td>
                    <span class="chip" :class="user.role === 'ADMINISTRATOR' ? 'chip--amber' : 'chip--blue'">
                      {{ user.role }}
                    </span>
                  </td>
                  <td class="cell-muted">{{ user.auth_mode }}</td>
                  <td>
                    <span class="users-status" :class="user.active ? 'users-status--on' : 'users-status--off'">
                      {{ user.active ? 'ACTIVE' : 'DISABLED' }}
                    </span>
                  </td>
                  <td class="cell-right">
                    <div class="users-actions">
                      <button class="btn btn--secondary btn--small" type="button" @click="openEdit(user)">
                        Edit
                      </button>
                      <button
                        class="btn btn--secondary btn--small users-actions__toggle"
                        :class="user.active ? 'users-actions__toggle--disable' : 'users-actions__toggle--enable'"
                        type="button"
                        :disabled="user.id === currentUserId"
                        @click="toggleActive(user)"
                      >
                        {{ user.active ? 'Disable' : 'Enable' }}
                      </button>
                      <button
                        class="btn btn--danger-ghost btn--small"
                        type="button"
                        :disabled="user.id === currentUserId"
                        @click="deleteUser(user)"
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
                <tr v-if="!users.length">
                  <td colspan="7">
                    <div class="empty-state">No users found.</div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </article>
    </div>

    <UserFormCard
      v-if="showModal"
      :user="editingUser"
      @close="closeModal"
      @saved="fetchUsers"
    />
  </Layout>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import Layout from '../components/Layout.vue'
import UserFormCard from '../components/UserFormCard.vue'
import { api } from '../lib/api'
import { getUserId } from '../lib/auth'

const users = ref([])
const searchQuery = ref('')
const showModal = ref(false)
const editingUser = ref(null)
const error = ref('')
const loading = ref(false)
const currentUserId = getUserId()

function openAdd() {
  editingUser.value = null
  showModal.value = true
}

function openEdit(user) {
  editingUser.value = user
  showModal.value = true
}

function closeModal() {
  showModal.value = false
  editingUser.value = null
}

async function fetchUsers() {
  loading.value = true
  try {
    const query = searchQuery.value.trim()
    users.value = await api.get(`/api/v1/users${query ? `?q=${encodeURIComponent(query)}` : ''}`)
    error.value = ''
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

function clearSearch() {
  searchQuery.value = ''
  fetchUsers()
}

async function toggleActive(user) {
  try {
    await api.put(`/api/v1/users/${user.id}`, { active: !user.active })
    await fetchUsers()
  } catch (err) {
    error.value = err.message
  }
}

async function deleteUser(user) {
  if (!window.confirm(`Delete user ${user.username}?`)) return
  try {
    await api.delete(`/api/v1/users/${user.id}`)
    await fetchUsers()
  } catch (err) {
    error.value = err.message
  }
}

onMounted(fetchUsers)
</script>

<style scoped>
.users-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.users-toolbar__search {
  flex: 1 1 260px;
  max-width: 420px;
}

.users-identity {
  display: flex;
  align-items: center;
  gap: 9px;
}

.users-status {
  font-weight: 700;
  letter-spacing: 0.04em;
}

.users-status--on { color: var(--positive); }
.users-status--off { color: var(--danger-indicator); }

.users-actions {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
  flex-wrap: wrap;
}

.users-actions__toggle--disable { color: var(--warning); }
.users-actions__toggle--enable { color: var(--positive); }

.users-actions .btn:disabled {
  opacity: 0.3;
}
</style>

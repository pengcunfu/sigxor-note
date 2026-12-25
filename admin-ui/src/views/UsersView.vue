<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, errorMessage } from '@/api'
import type { AdminFileInfo, AdminListResponse, AdminSpaceInfo, AdminUserInfo } from '@/types'
import { showToast } from '@/composables/useToast'
import { clearSession, session } from '@/stores/session'
import Icon from '@/components/Icon.vue'
import UserTable from '@/components/UserTable.vue'
import UserDetailDrawer from '@/components/UserDetailDrawer.vue'
import AppModal from '@/components/AppModal.vue'

const route = useRoute()
const router = useRouter()

const users = ref<AdminUserInfo[]>([])
const query = ref('')
const loading = ref(false)
const refreshing = ref(false)
const error = ref('')
let searchTimer = 0
let requestId = 0

const selectedUser = ref<AdminUserInfo | null>(null)
const spaces = ref<AdminSpaceInfo[]>([])
const openSpaceId = ref<string | null>(null)
const files = ref<AdminFileInfo[]>([])
const loadingDetail = ref(false)

const modal = ref<'create' | 'reset' | null>(null)
const modalError = ref('')
const modalSubmitting = ref(false)
const createForm = reactive({ username: '', password: '', isAdmin: false })
const resetForm = reactive<{ user: AdminUserInfo | null; password: string }>({ user: null, password: '' })

async function loadUsers(showNotice = false): Promise<void> {
  const id = ++requestId
  loading.value = true
  error.value = ''
  try {
    const keyword = query.value.trim()
    const suffix = keyword ? `?query=${encodeURIComponent(keyword)}` : ''
    const result = await api<AdminListResponse<AdminUserInfo>>(`/api/admin/users${suffix}`)
    if (id !== requestId) return
    users.value = result.items ?? []
    if (selectedUser.value) {
      const updated = users.value.find((user) => user.id === selectedUser.value?.id)
      if (updated) selectedUser.value = updated
    }
    if (showNotice) showToast('用户列表已刷新', 'ok')
  } catch (e) {
    if (id !== requestId) return
    error.value = errorMessage(e)
    if (showNotice) showToast(error.value, 'error')
  } finally {
    if (id === requestId) loading.value = false
  }
}

async function loadUserSpaces(userId: string, silent = false): Promise<void> {
  loadingDetail.value = true
  try {
    const result = await api<AdminListResponse<AdminSpaceInfo>>(
      `/api/admin/users/${encodeURIComponent(userId)}/spaces`,
    )
    if (selectedUser.value?.id !== userId) return
    spaces.value = result.items ?? []
  } catch (e) {
    if (!silent) showToast(errorMessage(e), 'error')
  } finally {
    loadingDetail.value = false
  }
}

async function refreshAll(): Promise<void> {
  refreshing.value = true
  try {
    await loadUsers(true)
    if (selectedUser.value) await loadUserSpaces(selectedUser.value.id, true)
  } finally {
    refreshing.value = false
  }
}

function openDetail(user: AdminUserInfo, syncQuery = true): void {
  if (selectedUser.value?.id === user.id) return
  selectedUser.value = user
  openSpaceId.value = null
  spaces.value = []
  files.value = []
  void loadUserSpaces(user.id)
  if (syncQuery && route.query.user !== user.id) {
    void router.replace({ path: '/users', query: { ...route.query, user: user.id } })
  }
}

function closeDetail(): void {
  selectedUser.value = null
  openSpaceId.value = null
  spaces.value = []
  files.value = []
  if (route.query.user) {
    const nextQuery = { ...route.query }
    delete nextQuery.user
    void router.replace({ path: '/users', query: nextQuery })
  }
}

async function toggleSpaceFiles(space: AdminSpaceInfo): Promise<void> {
  if (openSpaceId.value === space.id) {
    openSpaceId.value = null
    files.value = []
    return
  }
  try {
    const result = await api<AdminListResponse<AdminFileInfo>>(
      `/api/admin/spaces/${encodeURIComponent(space.id)}/files`,
    )
    openSpaceId.value = space.id
    files.value = result.items ?? []
  } catch (e) {
    showToast(errorMessage(e), 'error')
  }
}

async function deleteSpace(space: AdminSpaceInfo): Promise<void> {
  if (!window.confirm(`确定删除备份空间「${space.name}」吗？空间内全部云端文件将被移除，且无法恢复。`)) return
  try {
    await api(`/api/admin/spaces/${encodeURIComponent(space.id)}`, { method: 'DELETE' })
    showToast('已删除备份空间', 'ok')
    if (openSpaceId.value === space.id) {
      openSpaceId.value = null
      files.value = []
    }
    if (selectedUser.value) await loadUserSpaces(selectedUser.value.id, true)
    await loadUsers()
  } catch (e) {
    showToast(errorMessage(e), 'error')
  }
}

function openCreateUser(): void {
  createForm.username = ''
  createForm.password = ''
  createForm.isAdmin = false
  modalError.value = ''
  modal.value = 'create'
}

function openResetPassword(user: AdminUserInfo): void {
  resetForm.user = user
  resetForm.password = ''
  modalError.value = ''
  modal.value = 'reset'
}

function closeModal(): void {
  if (modalSubmitting.value) return
  modal.value = null
  modalError.value = ''
  resetForm.user = null
  resetForm.password = ''
}

async function submitModal(): Promise<void> {
  if (modalSubmitting.value) return
  modalSubmitting.value = true
  modalError.value = ''
  try {
    if (modal.value === 'create') {
      const body = {
        username: createForm.username.trim(),
        password: createForm.password,
        isAdmin: createForm.isAdmin,
      }
      await api('/api/admin/users', { method: 'POST', body })
      modalSubmitting.value = false
      closeModal()
      showToast(`已创建用户 ${body.username}`, 'ok')
      await loadUsers()
    } else if (modal.value === 'reset' && resetForm.user) {
      await api(`/api/admin/users/${encodeURIComponent(resetForm.user.id)}`, {
        method: 'PATCH',
        body: { password: resetForm.password },
      })
      modalSubmitting.value = false
      closeModal()
      showToast('已重置密码', 'ok')
      await loadUsers()
    }
  } catch (e) {
    modalError.value = errorMessage(e)
  } finally {
    modalSubmitting.value = false
  }
}

async function toggleUserDisabled(user: AdminUserInfo): Promise<void> {
  const next = !user.disabled
  if (
    next &&
    !window.confirm(`确定禁用用户「${user.username}」吗？禁用后该用户无法登录，已登录的客户端会失效。`)
  ) {
    return
  }
  try {
    await api(`/api/admin/users/${encodeURIComponent(user.id)}`, {
      method: 'PATCH',
      body: { disabled: next },
    })
    showToast(next ? '已禁用用户' : '已启用用户', 'ok')
    await loadUsers()
  } catch (e) {
    showToast(errorMessage(e), 'error')
  }
}

async function toggleUserAdmin(user: AdminUserInfo): Promise<void> {
  const next = !user.isAdmin
  if (!next && !window.confirm(`确定取消「${user.username}」的管理员权限吗？`)) return
  try {
    await api(`/api/admin/users/${encodeURIComponent(user.id)}`, {
      method: 'PATCH',
      body: { isAdmin: next },
    })
    if (session.me && session.me.id === user.id && !next) {
      clearSession()
      session.loginError = '已取消自己的管理员权限，请使用管理员账号重新登录'
      session.ready = true
      await router.replace({ path: '/login' })
      return
    }
    showToast(next ? '已设为管理员' : '已取消管理员权限', 'ok')
    await loadUsers()
  } catch (e) {
    showToast(errorMessage(e), 'error')
  }
}

async function deleteUser(user: AdminUserInfo): Promise<void> {
  if (
    !window.confirm(`确定删除用户「${user.username}」吗？其全部备份空间与云端文件都会被移除，且无法恢复。`)
  ) {
    return
  }
  try {
    await api(`/api/admin/users/${encodeURIComponent(user.id)}`, { method: 'DELETE' })
    showToast('已删除用户', 'ok')
    if (selectedUser.value?.id === user.id) closeDetail()
    await loadUsers()
  } catch (e) {
    showToast(errorMessage(e), 'error')
  }
}

watch(query, () => {
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    void loadUsers()
  }, 200)
})

watch(
  () => route.query.user,
  (value) => {
    if (!value) {
      if (selectedUser.value) {
        selectedUser.value = null
        openSpaceId.value = null
        spaces.value = []
        files.value = []
      }
      return
    }
    if (typeof value !== 'string' || selectedUser.value?.id === value) return
    const user = users.value.find((item) => item.id === value)
    if (user) openDetail(user, false)
  },
)

onMounted(async () => {
  await loadUsers()
  const userId = typeof route.query.user === 'string' ? route.query.user : ''
  if (userId) {
    const user = users.value.find((item) => item.id === userId)
    if (user) openDetail(user, false)
  }
})

onBeforeUnmount(() => {
  window.clearTimeout(searchTimer)
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">用户管理</h1>
        <p class="page-subtitle">管理可登录客户端的账号，查看云端备份空间与文件</p>
      </div>
      <div class="page-actions">
        <button class="btn" type="button" :disabled="refreshing" @click="refreshAll">
          <Icon name="refresh" :size="16" :class="{ spin: refreshing }" />
          <span>{{ refreshing ? '刷新中…' : '刷新' }}</span>
        </button>
        <button class="btn primary" type="button" @click="openCreateUser">
          <Icon name="user-plus" :size="16" />
          <span>新建用户</span>
        </button>
      </div>
    </div>

    <div v-if="error" class="alert error">
      <Icon name="alert" :size="18" />
      <span>{{ error }}</span>
    </div>

    <section class="card">
      <div class="table-toolbar">
        <div class="search-box">
          <Icon name="search" :size="16" />
          <input v-model="query" class="search-input" placeholder="搜索用户名" aria-label="搜索用户名" />
        </div>
        <span class="toolbar-meta">共 {{ users.length }} 位用户</span>
      </div>

      <UserTable
        :users="users"
        :current-user-id="session.me?.id ?? ''"
        :selected-user-id="selectedUser?.id ?? null"
        :loading="loading"
        @detail="openDetail"
        @reset-password="openResetPassword"
        @toggle-disabled="toggleUserDisabled"
        @toggle-admin="toggleUserAdmin"
        @remove="deleteUser"
      />
    </section>

    <UserDetailDrawer
      v-if="selectedUser"
      :user="selectedUser"
      :spaces="spaces"
      :open-space-id="openSpaceId"
      :files="files"
      :loading="loadingDetail"
      @close="closeDetail"
      @toggle-files="toggleSpaceFiles"
      @delete-space="deleteSpace"
    />

    <AppModal
      v-if="modal"
      :title="modal === 'reset' && resetForm.user ? `重置密码：${resetForm.user.username}` : '新建用户'"
      :submit-text="modal === 'reset' ? '重置密码' : '创建用户'"
      :error="modalError"
      :submitting="modalSubmitting"
      @close="closeModal"
      @submit="submitModal"
    >
      <template v-if="modal === 'create'">
        <label class="form-field">
          <span class="field-label">用户名</span>
          <input
            v-model="createForm.username"
            class="input"
            required
            placeholder="3-32 位字母、数字、下划线、短横线或点"
            autocomplete="off"
          />
        </label>
        <label class="form-field">
          <span class="field-label">密码</span>
          <input
            v-model="createForm.password"
            class="input"
            type="password"
            required
            placeholder="至少 6 位"
            autocomplete="new-password"
          />
        </label>
        <label class="check-field">
          <input v-model="createForm.isAdmin" type="checkbox" />
          <span>设为管理员</span>
        </label>
      </template>
      <template v-else-if="modal === 'reset'">
        <label class="form-field">
          <span class="field-label">新密码</span>
          <input
            v-model="resetForm.password"
            class="input"
            type="password"
            required
            placeholder="至少 6 位"
            autocomplete="new-password"
          />
        </label>
        <p class="form-hint">重置后该用户已登录的客户端会被强制退出。</p>
      </template>
    </AppModal>
  </div>
</template>

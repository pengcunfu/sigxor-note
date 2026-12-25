<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { api, errorMessage, setToken, setUnauthorizedHandler } from '@/api'
import type {
  AdminFileInfo,
  AdminListResponse,
  AdminOverview,
  AdminSettings,
  AdminSpaceInfo,
  AdminUserInfo,
  AuthResponse,
  Me,
} from '@/types'
import LoginView from '@/components/LoginView.vue'
import OverviewStats from '@/components/OverviewStats.vue'
import UserTable from '@/components/UserTable.vue'
import UserDetailPanel from '@/components/UserDetailPanel.vue'
import SettingsCard from '@/components/SettingsCard.vue'
import AppModal from '@/components/AppModal.vue'
import ToastHost from '@/components/ToastHost.vue'

const TOKEN_KEY = 'signote.admin.token'

function readToken(): string {
  try {
    return sessionStorage.getItem(TOKEN_KEY) ?? ''
  } catch {
    return ''
  }
}

function persistToken(value: string): void {
  try {
    if (value) sessionStorage.setItem(TOKEN_KEY, value)
    else sessionStorage.removeItem(TOKEN_KEY)
  } catch {
    // 隐私模式等场景下 sessionStorage 不可用，只保留内存中的令牌
  }
}

const token = ref(readToken())
setToken(token.value)

const booting = ref(true)
const me = ref<Me | null>(null)
const loggingIn = ref(false)
const loginError = ref('')

const overview = ref<AdminOverview | null>(null)
const users = ref<AdminUserInfo[]>([])
const query = ref('')
const loadingUsers = ref(false)
const refreshing = ref(false)
const globalError = ref('')

const selectedUserId = ref<string | null>(null)
const spaces = ref<AdminSpaceInfo[]>([])
const openSpaceId = ref<string | null>(null)
const files = ref<AdminFileInfo[]>([])
const loadingDetail = ref(false)

const modal = ref<'create' | 'reset' | null>(null)
const modalError = ref('')
const modalSubmitting = ref(false)
const createForm = reactive({ username: '', password: '', isAdmin: false })
const resetForm = reactive<{ user: AdminUserInfo | null; password: string }>({ user: null, password: '' })

const toast = ref<{ message: string; kind: 'ok' | 'error' } | null>(null)
let toastTimer = 0
let searchTimer = 0
let usersRequestId = 0

const selectedUser = computed(() => users.value.find((user) => user.id === selectedUserId.value) ?? null)

const modalTitle = computed(() =>
  modal.value === 'reset' && resetForm.user ? `重置密码：${resetForm.user.username}` : '新建用户',
)
const modalSubmitText = computed(() => (modal.value === 'reset' ? '重置密码' : '创建'))

function showToast(message: string, kind: 'ok' | 'error' = 'ok'): void {
  toast.value = { message, kind }
  window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => {
    toast.value = null
  }, 3200)
}

function writeToken(value: string): void {
  token.value = value
  setToken(value)
  persistToken(value)
}

function clearSession(): void {
  writeToken('')
  me.value = null
  selectedUserId.value = null
  spaces.value = []
  openSpaceId.value = null
  files.value = []
}

setUnauthorizedHandler(() => {
  clearSession()
  loginError.value = '登录已失效，请重新登录'
})

async function loadOverview(): Promise<void> {
  overview.value = await api<AdminOverview>('/api/admin/overview')
}

async function loadUsers(): Promise<void> {
  const requestId = ++usersRequestId
  loadingUsers.value = true
  try {
    const keyword = query.value.trim()
    const suffix = keyword ? `?query=${encodeURIComponent(keyword)}` : ''
    const result = await api<AdminListResponse<AdminUserInfo>>(`/api/admin/users${suffix}`)
    if (requestId === usersRequestId) {
      users.value = result.items ?? []
    }
  } finally {
    if (requestId === usersRequestId) {
      loadingUsers.value = false
    }
  }
}

async function loadUserDetail(userId: string, silent = false): Promise<void> {
  loadingDetail.value = true
  try {
    const result = await api<AdminListResponse<AdminSpaceInfo>>(
      `/api/admin/users/${encodeURIComponent(userId)}/spaces`,
    )
    if (selectedUserId.value !== userId) return
    spaces.value = result.items ?? []
  } catch (error) {
    if (!silent) showToast(errorMessage(error), 'error')
  } finally {
    loadingDetail.value = false
  }
}

async function refreshAll(): Promise<void> {
  refreshing.value = true
  globalError.value = ''
  try {
    await Promise.all([loadOverview(), loadUsers()])
    if (selectedUserId.value) {
      await loadUserDetail(selectedUserId.value, true)
    }
  } catch (error) {
    globalError.value = errorMessage(error)
  } finally {
    refreshing.value = false
  }
}

async function handleLogin(username: string, password: string): Promise<void> {
  if (loggingIn.value) return
  loggingIn.value = true
  loginError.value = ''
  try {
    const auth = await api<AuthResponse>('/api/admin/login', {
      method: 'POST',
      body: { username, password },
    })
    writeToken(auth.token)
    const meInfo = await api<Me>('/api/me')
    if (!meInfo.isAdmin) {
      clearSession()
      loginError.value = '当前账号没有管理员权限'
      return
    }
    me.value = meInfo
  } catch (error) {
    clearSession()
    loginError.value = errorMessage(error)
    return
  } finally {
    loggingIn.value = false
  }
  await refreshAll()
}

async function handleLogout(): Promise<void> {
  try {
    await api('/api/auth/logout', { method: 'POST' })
  } catch {
    // 忽略退出请求失败，本地会话照常清理
  }
  clearSession()
  loginError.value = ''
}

function closeDetail(): void {
  selectedUserId.value = null
  openSpaceId.value = null
  spaces.value = []
  files.value = []
}

function toggleDetail(user: AdminUserInfo): void {
  if (selectedUserId.value === user.id) {
    closeDetail()
    return
  }
  selectedUserId.value = user.id
  openSpaceId.value = null
  spaces.value = []
  files.value = []
  void loadUserDetail(user.id)
  void nextTick(() => {
    document.getElementById('user-detail')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  })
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
  } catch (error) {
    showToast(errorMessage(error), 'error')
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
    await refreshAll()
  } catch (error) {
    showToast(errorMessage(error), 'error')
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
      await refreshAll()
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
  } catch (error) {
    modalError.value = errorMessage(error)
  } finally {
    modalSubmitting.value = false
  }
}

async function toggleUserDisabled(user: AdminUserInfo): Promise<void> {
  const next = !user.disabled
  if (next && !window.confirm(`确定禁用用户「${user.username}」吗？禁用后该用户无法登录，已登录的客户端会失效。`)) {
    return
  }
  try {
    await api(`/api/admin/users/${encodeURIComponent(user.id)}`, {
      method: 'PATCH',
      body: { disabled: next },
    })
    showToast(next ? '已禁用用户' : '已启用用户', 'ok')
    await refreshAll()
  } catch (error) {
    showToast(errorMessage(error), 'error')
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
    if (me.value && me.value.id === user.id && !next) {
      clearSession()
      loginError.value = '已取消自己的管理员权限，请使用管理员账号重新登录'
      return
    }
    showToast(next ? '已设为管理员' : '已取消管理员权限', 'ok')
    await refreshAll()
  } catch (error) {
    showToast(errorMessage(error), 'error')
  }
}

async function deleteUser(user: AdminUserInfo): Promise<void> {
  if (!window.confirm(`确定删除用户「${user.username}」吗？其全部备份空间与云端文件都会被移除，且无法恢复。`)) {
    return
  }
  try {
    await api(`/api/admin/users/${encodeURIComponent(user.id)}`, { method: 'DELETE' })
    showToast('已删除用户', 'ok')
    if (selectedUserId.value === user.id) closeDetail()
    await refreshAll()
  } catch (error) {
    showToast(errorMessage(error), 'error')
  }
}

async function updateRegistration(next: boolean): Promise<boolean> {
  try {
    const settings = await api<AdminSettings>('/api/admin/settings', {
      method: 'PUT',
      body: { allowRegistration: next },
    })
    if (overview.value) {
      overview.value.allowRegistration = settings.allowRegistration
      overview.value.registrationLocked = settings.registrationLocked
    }
    showToast(settings.allowRegistration ? '已开放注册' : '已关闭注册', 'ok')
    return true
  } catch (error) {
    showToast(errorMessage(error), 'error')
    return false
  }
}

watch(query, () => {
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    void loadUsers().catch((error) => showToast(errorMessage(error), 'error'))
  }, 200)
})

onBeforeUnmount(() => {
  window.clearTimeout(searchTimer)
  window.clearTimeout(toastTimer)
})

async function boot(): Promise<void> {
  if (!token.value) {
    booting.value = false
    return
  }
  try {
    const meInfo = await api<Me>('/api/me')
    if (!meInfo.isAdmin) {
      clearSession()
      loginError.value = '当前账号没有管理员权限'
      return
    }
    me.value = meInfo
    await refreshAll()
  } catch (error) {
    if (token.value) {
      loginError.value = errorMessage(error)
    }
  } finally {
    booting.value = false
  }
}

onMounted(() => {
  void boot()
})
</script>

<template>
  <div v-if="booting" class="boot-screen">正在加载…</div>
  <LoginView
    v-else-if="!me"
    :submitting="loggingIn"
    :error="loginError"
    @submit="handleLogin"
  />
  <div v-else class="app-shell">
    <header class="topbar">
      <div class="brand">SigNote <span>管理后台</span></div>
      <div class="top-right">
        <span>{{ me?.username }}</span>
        <button class="btn ghost small" :disabled="refreshing" @click="refreshAll">
          {{ refreshing ? '刷新中…' : '刷新' }}
        </button>
        <button class="btn ghost small" @click="handleLogout">退出登录</button>
      </div>
    </header>
    <main class="main">
      <div v-if="globalError" class="banner error">{{ globalError }}</div>
      <OverviewStats :overview="overview" />
      <section class="card">
        <div class="card-head">
          <div>
            <h2>用户管理</h2>
            <p class="muted">管理可登录客户端的账号，查看每个用户的云端备份空间与文件。</p>
          </div>
          <div class="toolbar">
            <input v-model="query" class="input" placeholder="搜索用户名" />
            <button class="btn primary" @click="openCreateUser">新建用户</button>
          </div>
        </div>
        <UserTable
          :users="users"
          :current-user-id="me?.id ?? ''"
          :selected-user-id="selectedUserId"
          :loading="loadingUsers"
          @detail="toggleDetail"
          @reset-password="openResetPassword"
          @toggle-disabled="toggleUserDisabled"
          @toggle-admin="toggleUserAdmin"
          @remove="deleteUser"
        />
      </section>
      <UserDetailPanel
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
      <SettingsCard
        v-if="overview"
        :allow-registration="overview?.allowRegistration ?? false"
        :registration-locked="overview?.registrationLocked ?? false"
        :apply-change="updateRegistration"
      />
    </main>

    <AppModal
      v-if="modal"
      :title="modalTitle"
      :submit-text="modalSubmitText"
      :error="modalError"
      :submitting="modalSubmitting"
      @close="closeModal"
      @submit="submitModal"
    >
      <template v-if="modal === 'create'">
        <label>
          用户名
          <input
            v-model="createForm.username"
            class="input"
            required
            placeholder="3-32 位字母、数字、下划线、短横线或点"
            autocomplete="off"
          />
        </label>
        <label>
          密码
          <input
            v-model="createForm.password"
            class="input"
            type="password"
            required
            placeholder="至少 6 位"
            autocomplete="new-password"
          />
        </label>
        <label class="check"><input v-model="createForm.isAdmin" type="checkbox" /> 设为管理员</label>
      </template>
      <template v-else-if="modal === 'reset'">
        <label>
          新密码
          <input
            v-model="resetForm.password"
            class="input"
            type="password"
            required
            placeholder="至少 6 位"
            autocomplete="new-password"
          />
        </label>
        <p class="muted">重置后该用户已登录的客户端会被强制退出。</p>
      </template>
    </AppModal>

    <ToastHost :toast="toast" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, errorMessage } from '@/api'
import type { AdminListResponse, AdminOverview, AdminUserInfo } from '@/types'
import { showToast } from '@/composables/useToast'
import { loadHealth } from '@/stores/server'
import Icon from '@/components/Icon.vue'
import StatCard from '@/components/StatCard.vue'
import { formatBytes, formatTime } from '@/utils'

const router = useRouter()

const overview = ref<AdminOverview | null>(null)
const users = ref<AdminUserInfo[]>([])
const loading = ref(false)
const error = ref('')

const recentUsers = computed(() =>
  [...users.value]
    .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime())
    .slice(0, 5),
)

const registrationOpen = computed(() => overview.value?.allowRegistration ?? false)

const apiBase = computed(() => {
  const configured = import.meta.env.VITE_API_BASE as string | undefined
  const base = configured ? configured.replace(/\/+$/, '') : window.location.origin
  return `${base}/api`
})

async function load(showNotice = false): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const [ov, list] = await Promise.all([
      api<AdminOverview>('/api/admin/overview'),
      api<AdminListResponse<AdminUserInfo>>('/api/admin/users'),
      loadHealth(true),
    ])
    overview.value = ov
    users.value = list.items ?? []
    if (showNotice) showToast('数据已刷新', 'ok')
  } catch (e) {
    error.value = errorMessage(e)
    if (showNotice) showToast(error.value, 'error')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">工作台</h1>
        <p class="page-subtitle">服务器运行概览与常用管理入口</p>
      </div>
      <div class="page-actions">
        <button class="btn" type="button" :disabled="loading" @click="load(true)">
          <Icon name="refresh" :size="16" :class="{ spin: loading }" />
          <span>{{ loading ? '刷新中…' : '刷新数据' }}</span>
        </button>
      </div>
    </div>

    <div v-if="error" class="alert error">
      <Icon name="alert" :size="18" />
      <span>{{ error }}</span>
    </div>

    <template v-if="loading && !overview">
      <div class="stats-grid">
        <div v-for="n in 5" :key="n" class="stat-card skeleton-card">
          <div class="skeleton skeleton-line short"></div>
          <div class="skeleton skeleton-line value"></div>
          <div class="skeleton skeleton-line"></div>
        </div>
      </div>
      <div class="dashboard-grid">
        <div class="card"><div class="skeleton skeleton-block"></div></div>
        <div class="card"><div class="skeleton skeleton-block"></div></div>
      </div>
    </template>

    <template v-else-if="overview">
      <div class="stats-grid">
        <StatCard
          label="用户总数"
          :value="overview.userCount"
          :sub="`启用 ${overview.activeUserCount} · 管理员 ${overview.adminCount}`"
          icon="users"
          tone="primary"
        />
        <StatCard label="备份空间" :value="overview.spaceCount" sub="云端同步空间总数" icon="folder" tone="violet" />
        <StatCard label="备份文件" :value="overview.fileCount" sub="未删除文件数" icon="file" tone="cyan" />
        <StatCard
          label="存储占用"
          :value="formatBytes(overview.storageBytes)"
          :sub="`去重内容 ${formatBytes(overview.blobBytes)} · ${overview.blobCount} 个对象`"
          icon="hard-drive"
          tone="warning"
        />
        <StatCard
          label="开放注册"
          :value="overview.allowRegistration ? '开放' : '已关闭'"
          :sub="`服务端 v${overview.version}`"
          icon="shield"
          :tone="overview.allowRegistration ? 'success' : 'danger'"
        />
      </div>

      <div class="dashboard-grid">
        <section class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">最近用户</h2>
              <p class="card-desc">按创建时间展示最新账号</p>
            </div>
            <button class="btn ghost small" type="button" @click="router.push('/users')">
              <span>查看全部</span>
              <Icon name="arrow-right" :size="15" />
            </button>
          </div>

          <div v-if="recentUsers.length === 0" class="empty-state">
            <Icon name="users" :size="28" />
            <p>暂无用户</p>
          </div>
          <ul v-else class="recent-list">
            <li
              v-for="user in recentUsers"
              :key="user.id"
              class="recent-item"
              @click="router.push({ path: '/users', query: { user: user.id } })"
            >
              <div class="user-avatar soft">{{ user.username.slice(0, 1).toUpperCase() }}</div>
              <div class="recent-main">
                <div class="recent-name">
                  <strong>{{ user.username }}</strong>
                  <span :class="['badge', user.isAdmin ? 'admin' : 'neutral']">
                    {{ user.isAdmin ? '管理员' : '普通用户' }}
                  </span>
                  <span v-if="user.disabled" class="badge off">已禁用</span>
                </div>
                <span class="recent-sub">
                  创建于 {{ formatTime(user.createdAt) }} · 最近登录 {{ formatTime(user.lastLoginAt) }}
                </span>
              </div>
              <div class="recent-side">
                <span>{{ user.spaceCount }} 空间</span>
                <small>{{ formatBytes(user.storageBytes) }}</small>
              </div>
            </li>
          </ul>
        </section>

        <section class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">系统信息</h2>
              <p class="card-desc">当前服务端运行状态与接口地址</p>
            </div>
          </div>

          <dl class="info-list">
            <div class="info-row">
              <dt>运行状态</dt>
              <dd><span class="status-pill ok"><i></i>在线</span></dd>
            </div>
            <div class="info-row">
              <dt>服务端版本</dt>
              <dd class="mono">v{{ overview.version }}</dd>
            </div>
            <div class="info-row">
              <dt>注册策略</dt>
              <dd>
                <span :class="['badge', registrationOpen ? 'ok' : 'off']">
                  {{ registrationOpen ? '开放注册' : '已关闭注册' }}
                </span>
              </dd>
            </div>
            <div class="info-row">
              <dt>去重对象</dt>
              <dd>{{ overview.blobCount }} 个 · {{ formatBytes(overview.blobBytes) }}</dd>
            </div>
            <div class="info-row">
              <dt>接口地址</dt>
              <dd class="mono ellipsis" :title="apiBase">{{ apiBase }}</dd>
            </div>
          </dl>

          <div class="quick-actions">
            <button class="btn" type="button" @click="router.push('/users')">
              <Icon name="users" :size="16" />
              <span>管理用户</span>
            </button>
            <button class="btn" type="button" @click="router.push('/settings')">
              <Icon name="settings" :size="16" />
              <span>系统设置</span>
            </button>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

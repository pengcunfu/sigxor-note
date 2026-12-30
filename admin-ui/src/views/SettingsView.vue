<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, errorMessage } from '@/api'
import type { AdminSettings } from '@/types'
import { showToast } from '@/composables/useToast'
import { health, loadHealth } from '@/stores/server'
import { session } from '@/stores/session'
import Icon from '@/components/Icon.vue'

const settings = ref<AdminSettings | null>(null)
const loading = ref(false)
const saving = ref(false)
const error = ref('')

const version = computed(() => health.value?.version ?? '')
const serverName = computed(() => health.value?.name ?? 'SigxorNote Server')

const apiBase = computed(() => {
  const configured = import.meta.env.VITE_API_BASE as string | undefined
  const base = configured ? configured.replace(/\/+$/, '') : window.location.origin
  return `${base}/api`
})

async function load(showNotice = false): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const [result] = await Promise.all([
      api<AdminSettings>('/api/admin/settings'),
      loadHealth(true),
    ])
    settings.value = result
    if (showNotice) showToast('设置已刷新', 'ok')
  } catch (e) {
    error.value = errorMessage(e)
    if (showNotice) showToast(error.value, 'error')
  } finally {
    loading.value = false
  }
}

async function toggleRegistration(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const next = input.checked
  if (!settings.value) return
  saving.value = true
  try {
    const updated = await api<AdminSettings>('/api/admin/settings', {
      method: 'PUT',
      body: { allowRegistration: next },
    })
    settings.value = updated
    showToast(updated.allowRegistration ? '已开放注册' : '已关闭注册', 'ok')
  } catch (e) {
    input.checked = settings.value.allowRegistration
    showToast(errorMessage(e), 'error')
  } finally {
    saving.value = false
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
        <h1 class="page-title">系统设置</h1>
        <p class="page-subtitle">服务器运行参数与系统信息</p>
      </div>
      <div class="page-actions">
        <button class="btn" type="button" :disabled="loading" @click="load(true)">
          <Icon name="refresh" :size="16" :class="{ spin: loading }" />
          <span>{{ loading ? '刷新中…' : '刷新' }}</span>
        </button>
      </div>
    </div>

    <div v-if="error" class="alert error">
      <Icon name="alert" :size="18" />
      <span>{{ error }}</span>
    </div>

    <section class="card">
      <div class="card-head">
        <div>
          <h2 class="card-title">注册与访问</h2>
          <p class="card-desc">控制客户端是否可以自助注册账号，修改即时生效</p>
        </div>
      </div>

      <div v-if="!settings" class="empty-state small">
        <span>加载中…</span>
      </div>
      <div v-else class="setting-item">
        <div class="setting-icon"><Icon name="shield" :size="20" /></div>
        <div class="setting-main">
          <strong>开放注册</strong>
          <p v-if="settings.registrationLocked" class="setting-warn">
            <Icon name="lock" :size="14" />
            已通过环境变量 SIGXORNOTE_SERVER_ALLOW_REGISTRATION 强制关闭注册，后台无法开启。
          </p>
          <p v-else>关闭后客户端无法自行注册，只能由管理员在后台创建账号。</p>
        </div>
        <label class="switch" :class="{ disabled: settings.registrationLocked || saving }">
          <input
            type="checkbox"
            :checked="settings.allowRegistration"
            :disabled="settings.registrationLocked || saving"
            @change="toggleRegistration"
          />
          <span class="track"></span>
        </label>
      </div>
    </section>

    <section class="card">
      <div class="card-head">
        <div>
          <h2 class="card-title">系统信息</h2>
          <p class="card-desc">当前服务端与登录会话信息</p>
        </div>
      </div>

      <dl class="info-list">
        <div class="info-row">
          <dt>服务名称</dt>
          <dd>{{ serverName }}</dd>
        </div>
        <div class="info-row">
          <dt>服务端版本</dt>
          <dd class="mono">{{ version ? `v${version}` : '—' }}</dd>
        </div>
        <div class="info-row">
          <dt>接口地址</dt>
          <dd class="mono ellipsis" :title="apiBase">{{ apiBase }}</dd>
        </div>
        <div class="info-row">
          <dt>当前账号</dt>
          <dd>{{ session.me?.username }}</dd>
        </div>
        <div class="info-row">
          <dt>账号角色</dt>
          <dd><span class="badge admin">管理员</span></dd>
        </div>
        <div class="info-row">
          <dt>认证方式</dt>
          <dd>Bearer Token（30 天有效）</dd>
        </div>
      </dl>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { showToast } from '@/composables/useToast'
import { health, loadHealth } from '@/stores/server'
import { logout, session } from '@/stores/session'
import { theme, toggleTheme } from '@/stores/theme'

const route = useRoute()
const router = useRouter()

const COLLAPSE_KEY = 'sigxornote.admin.sidebar'

const navItems = [
  { to: '/dashboard', label: '工作台', icon: 'dashboard' },
  { to: '/users', label: '用户管理', icon: 'users' },
  { to: '/settings', label: '系统设置', icon: 'settings' },
]

const collapsed = ref(readCollapsed())
const mobileOpen = ref(false)
const mobileQuery = window.matchMedia('(max-width: 960px)')
const isMobile = ref(mobileQuery.matches)

const pageTitle = computed(() => (typeof route.meta.title === 'string' ? route.meta.title : ''))
const pageSection = computed(() => (typeof route.meta.section === 'string' ? route.meta.section : ''))
const avatarText = computed(() => (session.me?.username ?? 'A').slice(0, 1).toUpperCase())
const version = computed(() => health.value?.version ?? '')

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSE_KEY) === '1'
  } catch {
    return false
  }
}

function persistCollapsed(): void {
  try {
    localStorage.setItem(COLLAPSE_KEY, collapsed.value ? '1' : '0')
  } catch {
    // 忽略本地存储不可用
  }
}

function isActive(path: string): boolean {
  return route.path === path || route.path.startsWith(`${path}/`)
}

function onMenuClick(): void {
  if (isMobile.value) {
    mobileOpen.value = !mobileOpen.value
    return
  }
  collapsed.value = !collapsed.value
  persistCollapsed()
}

function onMediaChange(event: MediaQueryListEvent): void {
  isMobile.value = event.matches
  if (!event.matches) mobileOpen.value = false
}

async function handleLogout(): Promise<void> {
  await logout()
  showToast('已退出登录', 'ok')
  await router.replace({ path: '/login' })
}

watch(
  () => route.path,
  () => {
    mobileOpen.value = false
  },
)

onMounted(() => {
  mobileQuery.addEventListener('change', onMediaChange)
  void loadHealth()
})

onBeforeUnmount(() => {
  mobileQuery.removeEventListener('change', onMediaChange)
})
</script>

<template>
  <div class="admin-shell" :class="{ 'sidebar-collapsed': collapsed && !isMobile }">
    <div v-if="isMobile && mobileOpen" class="sidebar-overlay" @click="mobileOpen = false"></div>

    <aside class="sidebar" :class="{ collapsed: collapsed && !isMobile, 'mobile-open': mobileOpen }">
      <div class="sidebar-brand">
        <div class="brand-mark">S</div>
        <div v-if="!collapsed || isMobile" class="brand-text">
          <strong>SigxorNote</strong>
          <span>管理后台</span>
        </div>
      </div>

      <nav class="sidebar-nav" aria-label="主导航">
        <div v-if="!collapsed || isMobile" class="nav-section-label">导航</div>
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="nav-item"
          :class="{ active: isActive(item.to) }"
          :title="item.label"
          @click="mobileOpen = false"
        >
          <Icon :name="item.icon" :size="19" />
          <span v-if="!collapsed || isMobile" class="nav-label">{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="sidebar-footer">
        <span class="status-dot"></span>
        <div v-if="!collapsed || isMobile" class="sidebar-status">
          <span>服务端在线</span>
          <small>{{ version ? `v${version}` : 'SigxorNote Server' }}</small>
        </div>
      </div>
    </aside>

    <div class="main-shell">
      <header class="topbar">
        <div class="topbar-left">
          <button
            class="icon-btn"
            type="button"
            :aria-label="isMobile ? '打开导航' : '收起或展开侧边栏'"
            @click="onMenuClick"
          >
            <Icon name="menu" :size="20" />
          </button>
          <nav class="breadcrumb" aria-label="面包屑">
            <span class="breadcrumb-root">管理后台</span>
            <template v-if="pageSection">
              <Icon name="chevron-right" :size="14" class="breadcrumb-sep" />
              <span class="breadcrumb-section">{{ pageSection }}</span>
            </template>
            <template v-if="pageTitle">
              <Icon name="chevron-right" :size="14" class="breadcrumb-sep" />
              <span class="breadcrumb-current">{{ pageTitle }}</span>
            </template>
          </nav>
        </div>

        <div class="topbar-right">
          <button
            class="icon-btn"
            type="button"
            :aria-label="theme === 'dark' ? '切换到浅色主题' : '切换到深色主题'"
            :title="theme === 'dark' ? '浅色主题' : '深色主题'"
            @click="toggleTheme"
          >
            <Icon :name="theme === 'dark' ? 'sun' : 'moon'" :size="19" />
          </button>
          <div class="user-chip">
            <div class="user-avatar">{{ avatarText }}</div>
            <div class="user-meta">
              <strong>{{ session.me?.username }}</strong>
              <span>管理员</span>
            </div>
          </div>
          <button class="btn ghost small logout-btn" type="button" title="退出登录" @click="handleLogout">
            <Icon name="logout" :size="16" />
            <span>退出</span>
          </button>
        </div>
      </header>

      <main class="main-content">
        <router-view />
      </main>
    </div>
  </div>
</template>

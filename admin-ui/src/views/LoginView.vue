<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { login, session } from '@/stores/session'
import { theme, toggleTheme } from '@/stores/theme'

const route = useRoute()
const router = useRouter()

const username = ref('')
const password = ref('')

async function onSubmit(): Promise<void> {
  const ok = await login(username.value.trim(), password.value)
  if (!ok) return
  password.value = ''
  const redirect =
    typeof route.query.redirect === 'string' && route.query.redirect.startsWith('/')
      ? route.query.redirect
      : '/dashboard'
  await router.replace(redirect)
}
</script>

<template>
  <div class="login-page">
    <section class="login-hero">
      <div class="login-hero-top">
        <div class="brand-mark large">S</div>
        <div class="brand-text light">
          <strong>SigxorNote</strong>
          <span>管理后台</span>
        </div>
      </div>

      <div class="login-hero-main">
        <h1>统一、清晰、可扩展的<br />通用管理后台</h1>
        <p>集中管理账号、云端备份空间与服务器配置，前后端分离部署，随时掌握服务运行状态。</p>
        <ul class="login-features">
          <li>
            <span class="feature-icon"><Icon name="users" :size="18" /></span>
            <div>
              <strong>用户与权限</strong>
              <small>创建账号、重置密码、禁用启用与管理员授权</small>
            </div>
          </li>
          <li>
            <span class="feature-icon"><Icon name="folder" :size="18" /></span>
            <div>
              <strong>备份空间</strong>
              <small>查看每位用户的云端空间、文件与存储占用</small>
            </div>
          </li>
          <li>
            <span class="feature-icon"><Icon name="shield" :size="18" /></span>
            <div>
              <strong>服务器设置</strong>
              <small>实时开关用户注册，查看服务端版本与接口状态</small>
            </div>
          </li>
        </ul>
      </div>

      <div class="login-hero-foot">SigxorNote Server · 安全可靠的云端备份服务</div>
    </section>

    <section class="login-panel">
      <button
        class="icon-btn login-theme-btn"
        type="button"
        :aria-label="theme === 'dark' ? '切换到浅色主题' : '切换到深色主题'"
        :title="theme === 'dark' ? '浅色主题' : '深色主题'"
        @click="toggleTheme"
      >
        <Icon :name="theme === 'dark' ? 'sun' : 'moon'" :size="19" />
      </button>

      <form class="login-card" @submit.prevent="onSubmit">
        <div class="login-card-head">
          <h2>管理员登录</h2>
          <p>使用管理员账号登录，管理用户与云端备份空间。</p>
        </div>

        <div v-if="session.loginError" class="alert error">
          <Icon name="alert" :size="16" />
          <span>{{ session.loginError }}</span>
        </div>

        <label class="field">
          <span class="field-label">用户名</span>
          <span class="field-control">
            <Icon name="user" :size="17" />
            <input
              v-model="username"
              class="field-input"
              autocomplete="username"
              placeholder="请输入管理员用户名"
              required
            />
          </span>
        </label>

        <label class="field">
          <span class="field-label">密码</span>
          <span class="field-control">
            <Icon name="lock" :size="17" />
            <input
              v-model="password"
              class="field-input"
              type="password"
              autocomplete="current-password"
              placeholder="请输入登录密码"
              required
            />
          </span>
        </label>

        <button class="btn primary block login-submit" type="submit" :disabled="session.loggingIn">
          <Icon v-if="session.loggingIn" name="refresh" :size="17" class="spin" />
          <span>{{ session.loggingIn ? '登录中…' : '登录管理后台' }}</span>
        </button>

        <p class="login-tip"><Icon name="shield" :size="14" /> 仅管理员账号可登录管理后台</p>
      </form>
    </section>
  </div>
</template>

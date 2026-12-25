<script setup lang="ts">
import { ref } from 'vue'

defineProps<{
  submitting: boolean
  error: string
}>()

const emit = defineEmits<{
  submit: [username: string, password: string]
}>()

const username = ref('')
const password = ref('')

function onSubmit(): void {
  emit('submit', username.value.trim(), password.value)
}
</script>

<template>
  <div class="login-wrap">
    <form class="login-card" @submit.prevent="onSubmit">
      <div class="brand">SigNote <span>管理后台</span></div>
      <p class="sub">使用管理员账号登录，管理用户与云端备份空间。</p>
      <label>
        用户名
        <input v-model="username" class="input" autocomplete="username" required />
      </label>
      <label>
        密码
        <input v-model="password" class="input" type="password" autocomplete="current-password" required />
      </label>
      <button class="btn primary block" type="submit" :disabled="submitting">
        {{ submitting ? '登录中…' : '登录' }}
      </button>
      <div class="error">{{ error }}</div>
    </form>
  </div>
</template>

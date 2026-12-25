<script setup lang="ts">
import { useRouter } from 'vue-router'
import ToastHost from '@/components/ToastHost.vue'
import { configureUnauthorizedHandler } from '@/stores/session'

const router = useRouter()

configureUnauthorizedHandler(() => {
  if (router.currentRoute.value.path !== '/login') {
    void router.replace({ path: '/login' })
  }
})
</script>

<template>
  <router-view />
  <ToastHost />
</template>

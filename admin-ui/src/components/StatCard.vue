<script setup lang="ts">
import Icon from './Icon.vue'

withDefaults(
  defineProps<{
    label: string
    value: string | number
    sub?: string
    icon: string
    tone?: 'primary' | 'success' | 'warning' | 'danger' | 'violet' | 'cyan'
  }>(),
  { sub: '', tone: 'primary' },
)
</script>

<template>
  <div class="stat-card">
    <div class="stat-top">
      <span class="stat-label">{{ label }}</span>
      <span :class="['stat-icon', tone]"><Icon :name="icon" :size="19" /></span>
    </div>
    <div class="stat-value">{{ value }}</div>
    <div class="stat-sub">{{ sub }}</div>
  </div>
</template>

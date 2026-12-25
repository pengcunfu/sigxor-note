<script setup lang="ts">
defineProps<{
  toast: { message: string; kind: 'ok' | 'error' } | null
}>()
</script>

<template>
  <Transition name="toast">
    <div v-if="toast" :class="['toast', toast.kind]">{{ toast.message }}</div>
  </Transition>
</template>

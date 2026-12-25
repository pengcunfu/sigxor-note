<script setup lang="ts">
import { toast } from '@/composables/useToast'
import Icon from './Icon.vue'
</script>

<template>
  <Teleport to="body">
    <Transition name="toast">
      <div v-if="toast" :class="['toast', toast.kind]" role="status">
        <Icon :name="toast.kind === 'error' ? 'alert' : 'check'" :size="17" />
        <span>{{ toast.message }}</span>
      </div>
    </Transition>
  </Teleport>
</template>

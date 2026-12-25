<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'

const props = defineProps<{
  title: string
  submitText?: string
  error?: string
  submitting?: boolean
}>()

const emit = defineEmits<{
  close: []
  submit: []
}>()

const formRef = ref<HTMLFormElement | null>(null)

onMounted(() => {
  nextTick(() => {
    formRef.value?.querySelector<HTMLInputElement>('input')?.focus()
  })
})

function onMask(event: MouseEvent): void {
  if (event.target === event.currentTarget && !props.submitting) {
    emit('close')
  }
}
</script>

<template>
  <div class="modal-mask" @mousedown="onMask">
    <form ref="formRef" class="modal" @submit.prevent="emit('submit')">
      <h3>{{ title }}</h3>
      <div class="modal-body">
        <slot />
      </div>
      <div class="error">{{ error }}</div>
      <div class="modal-actions">
        <button type="button" class="btn" :disabled="submitting" @click="emit('close')">取消</button>
        <button type="submit" class="btn primary" :disabled="submitting">
          {{ submitting ? '提交中…' : submitText || '确定' }}
        </button>
      </div>
    </form>
  </div>
</template>

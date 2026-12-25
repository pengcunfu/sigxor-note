<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import Icon from './Icon.vue'

const props = withDefaults(
  defineProps<{
    title: string
    submitText?: string
    error?: string
    submitting?: boolean
  }>(),
  { submitText: '确定', error: '', submitting: false },
)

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
  <Teleport to="body">
    <div class="modal-mask" @mousedown="onMask">
      <form
        ref="formRef"
        class="modal"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
        @submit.prevent="emit('submit')"
        @keydown.esc="!submitting && emit('close')"
      >
        <div class="modal-head">
          <h3>{{ title }}</h3>
          <button
            type="button"
            class="icon-btn small"
            aria-label="关闭"
            :disabled="submitting"
            @click="emit('close')"
          >
            <Icon name="close" :size="18" />
          </button>
        </div>
        <div class="modal-body">
          <slot />
        </div>
        <div v-if="error" class="alert error modal-error">
          <Icon name="alert" :size="16" />
          <span>{{ error }}</span>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn" :disabled="submitting" @click="emit('close')">取消</button>
          <button type="submit" class="btn primary" :disabled="submitting">
            {{ submitting ? '提交中…' : submitText }}
          </button>
        </div>
      </form>
    </div>
  </Teleport>
</template>

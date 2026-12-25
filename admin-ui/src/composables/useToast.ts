import { ref } from 'vue'

export interface ToastItem {
  message: string
  kind: 'ok' | 'error'
}

export const toast = ref<ToastItem | null>(null)

let timer = 0

export function showToast(message: string, kind: 'ok' | 'error' = 'ok'): void {
  toast.value = { message, kind }
  window.clearTimeout(timer)
  timer = window.setTimeout(() => {
    toast.value = null
  }, 3200)
}

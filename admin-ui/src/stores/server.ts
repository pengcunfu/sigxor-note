import { ref } from 'vue'
import { api } from '@/api'
import type { HealthInfo } from '@/types'

export const health = ref<HealthInfo | null>(null)

let pending: Promise<void> | null = null

export function loadHealth(force = false): Promise<void> {
  if (health.value && !force) return Promise.resolve()
  if (pending && !force) return pending
  pending = api<HealthInfo>('/api/health')
    .then((info) => {
      health.value = info
    })
    .catch(() => {
      // 健康检查失败不阻塞页面，由各页面自行展示错误
    })
    .finally(() => {
      pending = null
    })
  return pending
}

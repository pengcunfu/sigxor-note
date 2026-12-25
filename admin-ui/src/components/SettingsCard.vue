<script setup lang="ts">
import { ref, watch } from 'vue'

const props = defineProps<{
  allowRegistration: boolean
  registrationLocked: boolean
  applyChange: (next: boolean) => Promise<boolean>
}>()

const checked = ref(props.allowRegistration)
const busy = ref(false)

watch(
  () => props.allowRegistration,
  (value) => {
    checked.value = value
  },
)

async function onChange(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const next = input.checked
  busy.value = true
  let ok = false
  try {
    ok = await props.applyChange(next)
  } finally {
    busy.value = false
  }
  if (ok) {
    checked.value = next
  } else {
    input.checked = props.allowRegistration
    checked.value = props.allowRegistration
  }
}
</script>

<template>
  <section class="card">
    <div class="card-head">
      <div>
        <h2>服务器设置</h2>
        <p class="muted">注册开关即时生效，也可通过环境变量 SIGNOTE_SERVER_ALLOW_REGISTRATION 强制关闭。</p>
      </div>
    </div>
    <div class="setting-row">
      <div>
        <strong>开放注册</strong>
        <p class="muted">
          {{
            registrationLocked
              ? '已通过环境变量 SIGNOTE_SERVER_ALLOW_REGISTRATION 强制关闭注册，后台无法开启。'
              : '关闭后客户端无法自行注册，只能由管理员在后台创建账号。'
          }}
        </p>
      </div>
      <label class="switch">
        <input type="checkbox" :checked="checked" :disabled="registrationLocked || busy" @change="onChange" />
        <span class="track"></span>
      </label>
    </div>
  </section>
</template>

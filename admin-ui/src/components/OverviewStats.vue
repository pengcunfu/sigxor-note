<script setup lang="ts">
import type { AdminOverview } from '@/types'
import { formatBytes } from '@/utils'

defineProps<{
  overview: AdminOverview | null
}>()
</script>

<template>
  <section v-if="overview" class="stats">
    <div class="stat">
      <div class="label">用户总数</div>
      <div class="value">{{ overview.userCount }}</div>
      <div class="sub">启用 {{ overview.activeUserCount }} · 管理员 {{ overview.adminCount }}</div>
    </div>
    <div class="stat">
      <div class="label">备份空间</div>
      <div class="value">{{ overview.spaceCount }}</div>
      <div class="sub">云端同步空间总数</div>
    </div>
    <div class="stat">
      <div class="label">备份文件</div>
      <div class="value">{{ overview.fileCount }}</div>
      <div class="sub">未删除文件数</div>
    </div>
    <div class="stat">
      <div class="label">存储占用</div>
      <div class="value">{{ formatBytes(overview.storageBytes) }}</div>
      <div class="sub">去重内容 {{ formatBytes(overview.blobBytes) }} · {{ overview.blobCount }} 个对象</div>
    </div>
    <div class="stat">
      <div class="label">开放注册</div>
      <div class="value stat-badge">
        <span :class="['badge', overview.allowRegistration ? 'ok' : 'off']">
          {{ overview.allowRegistration ? '开放' : '已关闭' }}
        </span>
      </div>
      <div class="sub">服务端 v{{ overview.version }}</div>
    </div>
  </section>
</template>

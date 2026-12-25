<script setup lang="ts">
import type { AdminFileInfo, AdminSpaceInfo, AdminUserInfo } from '@/types'
import { formatBytes, formatTime } from '@/utils'

defineProps<{
  user: AdminUserInfo
  spaces: AdminSpaceInfo[]
  openSpaceId: string | null
  files: AdminFileInfo[]
  loading: boolean
}>()

const emit = defineEmits<{
  close: []
  toggleFiles: [space: AdminSpaceInfo]
  deleteSpace: [space: AdminSpaceInfo]
}>()
</script>

<template>
  <section id="user-detail" class="card">
    <div class="detail-title">
      <h2>用户详情：{{ user.username }}</h2>
      <button class="btn small" @click="emit('close')">关闭</button>
    </div>
    <p class="muted">
      创建于 {{ formatTime(user.createdAt) }}
      {{ user.lastLoginAt ? ` · 最近登录 ${formatTime(user.lastLoginAt)}` : ' · 尚未登录' }}
    </p>
    <div class="subhead">云端备份空间（{{ spaces.length }}）</div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>空间名称</th>
            <th>文件数</th>
            <th>占用</th>
            <th>版本</th>
            <th>最近更新</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="loading && spaces.length === 0">
            <td colspan="6" class="empty">加载中…</td>
          </tr>
          <tr v-else-if="spaces.length === 0">
            <td colspan="6" class="empty">该用户还没有备份空间</td>
          </tr>
          <tr v-for="space in spaces" :key="space.id">
            <td><strong>{{ space.name }}</strong></td>
            <td>{{ space.fileCount }}</td>
            <td>{{ formatBytes(space.storageBytes) }}</td>
            <td class="mono">{{ space.rev }}</td>
            <td class="nowrap muted">{{ formatTime(space.updatedAt || space.createdAt) }}</td>
            <td>
              <div class="actions">
                <button class="btn small" @click="emit('toggleFiles', space)">
                  {{ openSpaceId === space.id ? '收起文件' : '查看文件' }}
                </button>
                <button class="btn small danger" @click="emit('deleteSpace', space)">删除空间</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="openSpaceId" class="nested">
      <div class="subhead">空间文件</div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>路径</th>
              <th>大小</th>
              <th>版本</th>
              <th>状态</th>
              <th>更新时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="files.length === 0">
              <td colspan="5" class="empty">该空间暂无文件</td>
            </tr>
            <tr v-for="file in files" :key="file.path">
              <td class="mono">{{ file.path }}</td>
              <td class="nowrap">{{ formatBytes(file.size) }}</td>
              <td class="mono">{{ file.rev }}</td>
              <td>
                <span :class="['badge', file.deleted ? 'off' : 'ok']">
                  {{ file.deleted ? '已删除' : '正常' }}
                </span>
              </td>
              <td class="nowrap muted">{{ formatTime(file.updatedAt) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

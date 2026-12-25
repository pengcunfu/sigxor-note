<script setup lang="ts">
import type { AdminFileInfo, AdminSpaceInfo, AdminUserInfo } from '@/types'
import { formatBytes, formatTime } from '@/utils'
import Icon from './Icon.vue'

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
  <Teleport to="body">
    <div class="drawer-overlay" @mousedown.self="emit('close')">
      <aside class="drawer-panel" role="dialog" aria-modal="true" :aria-label="`用户详情：${user.username}`">
        <header class="drawer-head">
          <div class="drawer-user">
            <div class="user-avatar">{{ user.username.slice(0, 1).toUpperCase() }}</div>
            <div>
              <h2>{{ user.username }}</h2>
              <div class="drawer-badges">
                <span :class="['badge', user.isAdmin ? 'admin' : 'neutral']">
                  {{ user.isAdmin ? '管理员' : '普通用户' }}
                </span>
                <span :class="['badge', user.disabled ? 'off' : 'ok']">
                  {{ user.disabled ? '已禁用' : '正常' }}
                </span>
              </div>
            </div>
          </div>
          <button class="icon-btn" type="button" aria-label="关闭" @click="emit('close')">
            <Icon name="close" :size="20" />
          </button>
        </header>

        <div class="drawer-body">
          <div class="drawer-meta">
            <div>
              <span>创建时间</span>
              <strong>{{ formatTime(user.createdAt) }}</strong>
            </div>
            <div>
              <span>最近登录</span>
              <strong>{{ user.lastLoginAt ? formatTime(user.lastLoginAt) : '尚未登录' }}</strong>
            </div>
            <div>
              <span>占用空间</span>
              <strong>{{ formatBytes(user.storageBytes) }}</strong>
            </div>
          </div>

          <section class="drawer-section">
            <div class="section-head">
              <h3>云端备份空间</h3>
              <span class="count-pill">{{ spaces.length }}</span>
            </div>

            <div v-if="loading && spaces.length === 0" class="empty-state small">
              <span>加载中…</span>
            </div>
            <div v-else-if="spaces.length === 0" class="empty-state small">
              <Icon name="folder" :size="24" />
              <p>该用户还没有备份空间</p>
            </div>
            <div v-else class="space-list">
              <div v-for="space in spaces" :key="space.id" class="space-item">
                <div class="space-row">
                  <div class="space-main">
                    <div class="space-title">
                      <Icon name="folder" :size="16" />
                      <strong>{{ space.name }}</strong>
                    </div>
                    <div class="space-meta">
                      <span>{{ space.fileCount }} 个文件</span>
                      <span>{{ formatBytes(space.storageBytes) }}</span>
                      <span>版本 {{ space.rev }}</span>
                      <span>{{ formatTime(space.updatedAt || space.createdAt) }}</span>
                    </div>
                  </div>
                  <div class="space-actions">
                    <button class="btn ghost small" type="button" @click="emit('toggleFiles', space)">
                      {{ openSpaceId === space.id ? '收起文件' : '查看文件' }}
                    </button>
                    <button class="btn danger-ghost small" type="button" @click="emit('deleteSpace', space)">
                      删除
                    </button>
                  </div>
                </div>

                <div v-if="openSpaceId === space.id" class="file-list">
                  <div v-if="files.length === 0" class="empty-state small">
                    <span>该空间暂无文件</span>
                  </div>
                  <div v-else class="table-wrap">
                    <table class="data-table compact">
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
              </div>
            </div>
          </section>
        </div>
      </aside>
    </div>
  </Teleport>
</template>

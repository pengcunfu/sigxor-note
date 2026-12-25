<script setup lang="ts">
import type { AdminUserInfo } from '@/types'
import { formatBytes, formatTime } from '@/utils'

defineProps<{
  users: AdminUserInfo[]
  currentUserId: string
  selectedUserId: string | null
  loading: boolean
}>()

const emit = defineEmits<{
  detail: [user: AdminUserInfo]
  resetPassword: [user: AdminUserInfo]
  toggleDisabled: [user: AdminUserInfo]
  toggleAdmin: [user: AdminUserInfo]
  remove: [user: AdminUserInfo]
}>()
</script>

<template>
  <div class="table-wrap">
    <table class="data-table">
      <thead>
        <tr>
          <th>用户</th>
          <th>角色</th>
          <th>状态</th>
          <th>备份空间</th>
          <th>文件数</th>
          <th>占用</th>
          <th>创建时间</th>
          <th>最近登录</th>
          <th class="col-actions">操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="loading && users.length === 0">
          <td colspan="9" class="empty-cell">加载中…</td>
        </tr>
        <tr v-else-if="users.length === 0">
          <td colspan="9" class="empty-cell">暂无用户</td>
        </tr>
        <tr
          v-for="user in users"
          :key="user.id"
          :class="{ 'row-selected': user.id === selectedUserId }"
        >
          <td>
            <div class="table-user">
              <div class="user-avatar soft small">{{ user.username.slice(0, 1).toUpperCase() }}</div>
              <div class="table-user-name">
                <strong>{{ user.username }}</strong>
                <span v-if="user.id === currentUserId" class="badge neutral">当前</span>
              </div>
            </div>
          </td>
          <td>
            <span :class="['badge', user.isAdmin ? 'admin' : 'neutral']">
              {{ user.isAdmin ? '管理员' : '普通用户' }}
            </span>
          </td>
          <td>
            <span :class="['badge', user.disabled ? 'off' : 'ok']">
              {{ user.disabled ? '已禁用' : '正常' }}
            </span>
          </td>
          <td>{{ user.spaceCount }}</td>
          <td>{{ user.fileCount }}</td>
          <td class="nowrap">{{ formatBytes(user.storageBytes) }}</td>
          <td class="nowrap muted">{{ formatTime(user.createdAt) }}</td>
          <td class="nowrap muted">{{ formatTime(user.lastLoginAt) }}</td>
          <td class="col-actions">
            <div class="table-actions">
              <button class="btn small" type="button" @click="emit('detail', user)">
                {{ user.id === selectedUserId ? '收起' : '查看' }}
              </button>
              <button class="btn small" type="button" @click="emit('resetPassword', user)">重置密码</button>
              <button class="btn small" type="button" @click="emit('toggleDisabled', user)">
                {{ user.disabled ? '启用' : '禁用' }}
              </button>
              <button class="btn small" type="button" @click="emit('toggleAdmin', user)">
                {{ user.isAdmin ? '取消管理员' : '设为管理员' }}
              </button>
              <button class="btn small danger-ghost" type="button" @click="emit('remove', user)">删除</button>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

export interface AuthResponse {
  token: string
  username: string
  isAdmin: boolean
}

export interface Me {
  id: string
  username: string
  isAdmin: boolean
}

export interface AdminOverview {
  userCount: number
  activeUserCount: number
  adminCount: number
  spaceCount: number
  fileCount: number
  storageBytes: number
  blobCount: number
  blobBytes: number
  allowRegistration: boolean
  registrationLocked: boolean
  version: string
}

export interface AdminUserInfo {
  id: string
  username: string
  isAdmin: boolean
  disabled: boolean
  createdAt: string
  lastLoginAt: string | null
  spaceCount: number
  fileCount: number
  storageBytes: number
}

export interface AdminSpaceInfo {
  id: string
  name: string
  rev: number
  fileCount: number
  storageBytes: number
  createdAt: string
  updatedAt: string | null
}

export interface AdminFileInfo {
  path: string
  hash: string
  size: number
  mtimeMs: number
  rev: number
  deleted: boolean
  updatedAt: string
}

export interface AdminListResponse<T> {
  items: T[]
}

export interface AdminSettings {
  allowRegistration: boolean
  registrationLocked: boolean
}

export interface HealthInfo {
  ok: boolean
  name: string
  version: string
  allowRegistration: boolean
}

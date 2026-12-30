import { reactive } from 'vue'
import { api, errorMessage, setToken, setUnauthorizedHandler } from '@/api'
import type { AuthResponse, Me } from '@/types'

const TOKEN_KEY = 'sigxornote.admin.token'

function readToken(): string {
  try {
    return sessionStorage.getItem(TOKEN_KEY) ?? ''
  } catch {
    return ''
  }
}

function persistToken(value: string): void {
  try {
    if (value) sessionStorage.setItem(TOKEN_KEY, value)
    else sessionStorage.removeItem(TOKEN_KEY)
  } catch {
    // 隐私模式等场景下 sessionStorage 不可用，只保留内存中的令牌
  }
}

export const session = reactive<{
  token: string
  me: Me | null
  ready: boolean
  loggingIn: boolean
  loginError: string
}>({
  token: readToken(),
  me: null,
  ready: false,
  loggingIn: false,
  loginError: '',
})

setToken(session.token)

export function writeToken(value: string): void {
  session.token = value
  setToken(value)
  persistToken(value)
}

export function clearSession(): void {
  writeToken('')
  session.me = null
}

export async function ensureSession(): Promise<void> {
  if (session.ready) return
  if (!session.token) {
    session.ready = true
    return
  }
  try {
    const me = await api<Me>('/api/me')
    if (!me.isAdmin) {
      clearSession()
      session.loginError = '当前账号没有管理员权限'
      return
    }
    session.me = me
  } catch (error) {
    clearSession()
    if (!session.loginError) session.loginError = errorMessage(error)
  } finally {
    session.ready = true
  }
}

export async function login(username: string, password: string): Promise<boolean> {
  if (session.loggingIn) return false
  session.loggingIn = true
  session.loginError = ''
  try {
    const auth = await api<AuthResponse>('/api/admin/login', {
      method: 'POST',
      body: { username, password },
    })
    writeToken(auth.token)
    const me = await api<Me>('/api/me')
    if (!me.isAdmin) {
      clearSession()
      session.loginError = '当前账号没有管理员权限'
      return false
    }
    session.me = me
    session.ready = true
    return true
  } catch (error) {
    clearSession()
    session.loginError = errorMessage(error)
    return false
  } finally {
    session.loggingIn = false
  }
}

export async function logout(): Promise<void> {
  try {
    await api('/api/auth/logout', { method: 'POST' })
  } catch {
    // 忽略退出请求失败，本地会话照常清理
  }
  clearSession()
  session.loginError = ''
  session.ready = true
}

export function configureUnauthorizedHandler(onUnauthorized: () => void): void {
  setUnauthorizedHandler(() => {
    clearSession()
    session.loginError = '登录已失效，请重新登录'
    session.ready = true
    onUnauthorized()
  })
}

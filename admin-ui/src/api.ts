export class ApiError extends Error {
  code: string
  status: number

  constructor(message: string, code: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/+$/, '')

let token = ''
let unauthorizedHandler: (() => void) | null = null

export function setToken(value: string): void {
  token = value
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler
}

interface RequestOptions {
  method?: string
  body?: unknown
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {}
  if (token) headers.Authorization = `Bearer ${token}`

  let body: string | undefined
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.body)
  }

  let response: Response
  try {
    response = await fetch(API_BASE + path, {
      method: options.method ?? 'GET',
      headers,
      body,
    })
  } catch (error) {
    const detail = error instanceof Error ? error.message : String(error)
    throw new ApiError(`无法连接服务器：${detail}`, 'network_error', 0)
  }

  let data: unknown = null
  const text = await response.text()
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = null
    }
  }

  if (!response.ok) {
    const payload = data as { error?: { code?: string; message?: string } } | null
    const message = payload?.error?.message || `请求失败（${response.status}）`
    const code = payload?.error?.code || ''
    const isLogin = path === '/api/admin/login' || path === '/api/auth/login'
    if (response.status === 401 && !isLogin) {
      unauthorizedHandler?.()
    }
    throw new ApiError(message, code, response.status)
  }

  return data as T
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message
  return String(error)
}

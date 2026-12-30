import { ref } from 'vue'

export type Theme = 'light' | 'dark'

const STORAGE_KEY = 'sigxornote.admin.theme'

function initialTheme(): Theme {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'light' || saved === 'dark') return saved
  } catch {
    // 忽略本地存储不可用
  }
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
    return 'dark'
  }
  return 'light'
}

export const theme = ref<Theme>(initialTheme())

export function applyTheme(value: Theme): void {
  theme.value = value
  document.documentElement.dataset.theme = value
  try {
    localStorage.setItem(STORAGE_KEY, value)
  } catch {
    // 忽略本地存储不可用
  }
}

export function initTheme(): void {
  applyTheme(theme.value)
}

export function toggleTheme(): void {
  applyTheme(theme.value === 'dark' ? 'light' : 'dark')
}

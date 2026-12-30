import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const devApiTarget = env.VITE_DEV_API_TARGET || 'http://localhost:5180'

  return {
    // 相对路径：部署在 nginx 根路径或 /admin/ 子路径下都能加载静态资源
    base: './',
    plugins: [vue()],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    build: {
      target: 'es2022',
      outDir: 'dist',
      emptyOutDir: true,
    },
    server: {
      port: 47322,
      strictPort: true,
      proxy: {
        // 本地开发把 /api 代理到 SigxorNote.Server（make server）
        '/api': {
          target: devApiTarget,
          changeOrigin: true,
        },
      },
    },
  }
})

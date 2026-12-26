import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  // Ports come from the shell or the project's root .env (FLASK_PORT, FRONTEND_PORT)
  const env = { ...loadEnv(mode, path.resolve(__dirname, '..'), ''), ...process.env }

  return {
    plugins: [vue()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, 'src'),
        '@locales': path.resolve(__dirname, '../locales')
      }
    },
    server: {
      port: Number(env.FRONTEND_PORT) || 3000,
      open: true,
      proxy: {
        '/api': {
          target: `http://localhost:${env.FLASK_PORT || 5001}`,
          changeOrigin: true,
          secure: false
        }
      }
    }
  }
})

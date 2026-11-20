import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

const APPS = ['officer', 'citizen', 'field', 'verify'] as const

/**
 * Dev-only SPA fallback: `/officer/applications` (no file extension) is served by
 * `/officer/index.html` so deep links work. In production Nginx `try_files` does this (P7.3).
 */
function spaFallback(): Plugin {
  return {
    name: 'dscc-spa-fallback',
    configureServer(server) {
      server.middlewares.use((req, _res, next) => {
        const url = req.url ?? ''
        const [pathname = '', query = ''] = url.split('?')
        for (const app of APPS) {
          const prefix = `/${app}/`
          if (pathname === `/${app}`) {
            req.url = `${prefix}index.html${query ? `?${query}` : ''}`
            break
          }
          if (pathname.startsWith(prefix) && !pathname.split('/').pop()?.includes('.')) {
            req.url = `${prefix}index.html${query ? `?${query}` : ''}`
            break
          }
        }
        next()
      })
    },
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), spaFallback()],
  appType: 'mpa',
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    // `nginx` is the Host header used by the Playwright container (make e2e); localhost is allowed by default.
    allowedHosts: ['nginx'],
    // Browser talks to Nginx on 8080; HMR websocket must use that port too.
    hmr: { clientPort: 8080, path: '/__hmr' },
  },
  build: {
    rollupOptions: {
      input: Object.fromEntries(
        APPS.map((a) => [a, path.resolve(import.meta.dirname, `${a}/index.html`)]),
      ),
    },
  },
})

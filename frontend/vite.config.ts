import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

const APPS = ['officer', 'citizen', 'field'] as const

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
  // H1: the prefix the built apps are served under. It is empty in development and "/erickshaw"
  // in production (docs/DEPLOY_SPECTRUMBD.md). The apps' own router basename is set from the same
  // variable (see src/shared/mountApp.tsx), so the two never drift apart.
  base: process.env.VITE_BASE_PATH ? `${process.env.VITE_BASE_PATH.replace(/\/+$/, '')}/` : '/',
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    // The browser talks to Nginx on the citizen (8080) or the officer (8090) port: the HMR websocket
    // follows the page's own port (W1.3), through the same Nginx path.
    hmr: { path: '/__hmr' },
  },
  build: {
    rollupOptions: {
      input: Object.fromEntries(
        APPS.map((a) => [a, path.resolve(import.meta.dirname, `${a}/index.html`)]),
      ),
    },
  },
})

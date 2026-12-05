import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, type RouteObject } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { AppProviders } from '@/shared/AppProviders'
import { AppAuthProvider } from '@/shared/auth/AuthProvider'
import type { AuthApp } from '@/shared/auth/oidcConfig'
import '@/shared/theme/tokens.css'

/**
 * The prefix every app is served under, e.g. `/citizen` in development and
 * `/erickshaw/citizen` in production (H1, docs/DEPLOY_SPECTRUMBD.md).
 *
 * It is read from the build-time variable `VITE_BASE_PATH`, which holds the **prefix without the
 * app's own name**: the production build passes `/erickshaw` and each app appends its own
 * (`/citizen`, `/officer`, `/field`). The default is empty, so the development behaviour is
 * unchanged.
 */
const BASE_PREFIX = (import.meta.env.VITE_BASE_PATH ?? '').replace(/\/+$/, '')

/** Common bootstrap used by each app's main.tsx. */
export function mountApp(basename: string, routes: RouteObject[], authApp?: AuthApp) {
  const router = createBrowserRouter(routes, { basename: `${BASE_PREFIX}${basename}` })
  const el = document.getElementById('root')
  if (!el) throw new Error('#root not found')
  createRoot(el).render(
    <StrictMode>
      <AppProviders>
        {authApp ? (
          <AppAuthProvider app={authApp}>
            <RouterProvider router={router} />
          </AppAuthProvider>
        ) : (
          <RouterProvider router={router} />
        )}
      </AppProviders>
    </StrictMode>,
  )
}

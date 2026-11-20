import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, type RouteObject } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { AppProviders } from '@/shared/AppProviders'
import '@/shared/theme/tokens.css'

/** Common bootstrap used by each app's main.tsx. */
export function mountApp(basename: string, routes: RouteObject[]) {
  const router = createBrowserRouter(routes, { basename })
  const el = document.getElementById('root')
  if (!el) throw new Error('#root not found')
  createRoot(el).render(
    <StrictMode>
      <AppProviders>
        <RouterProvider router={router} />
      </AppProviders>
    </StrictMode>,
  )
}

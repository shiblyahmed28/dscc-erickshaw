import { lazy } from 'react'
import type { RouteObject } from 'react-router'
import { OfficerLayout } from '@/shared/layout/OfficerLayout'
import { PlaceholderPage } from '@/shared/components/PlaceholderPage'
import { ForbiddenPage, NotFoundPage } from '@/shared/pages/ErrorPages'
import { ALL_MENU_ITEMS } from './menu'

const DashboardPage = lazy(() => import('./pages/DashboardPage'))

const placeholderRoutes: RouteObject[] = ALL_MENU_ITEMS.filter((i) => i.path !== '/').map((i) => ({
  path: i.path.slice(1),
  element: <PlaceholderPage titleKey={`nav:item.${i.key}`} phase={i.phase} />,
  handle: { titleKey: `nav:item.${i.key}` },
}))

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <OfficerLayout />,
    children: [
      { index: true, element: <DashboardPage />, handle: { titleKey: 'nav:item.dashboard' } },
      ...placeholderRoutes,
      { path: '403', element: <ForbiddenPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

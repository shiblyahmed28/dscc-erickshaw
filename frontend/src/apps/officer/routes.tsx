import { lazy } from 'react'
import type { RouteObject } from 'react-router'
import { OfficerLayout } from '@/shared/layout/OfficerLayout'
import { PlaceholderPage } from '@/shared/components/PlaceholderPage'
import { ForbiddenPage, NotFoundPage } from '@/shared/pages/ErrorPages'
import { ALL_MENU_ITEMS } from './menu'

const DashboardPage = lazy(() => import('./pages/DashboardPage'))
const AuditLogPage = lazy(() => import('@/features/audit/pages/AuditLogPage'))
const DevUploadPage = lazy(() => import('@/features/files/pages/DevUploadPage'))

const placeholderRoutes: RouteObject[] = ALL_MENU_ITEMS.filter(
  (i) => i.path !== '/' && !i.ready,
).map((i) => ({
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
      {
        path: 'admin/audit',
        element: <AuditLogPage />,
        handle: { titleKey: 'nav:item.audit' },
      },
      // Development-only demo of the FileUpload component (not built into production bundles' routes)
      ...(import.meta.env.DEV ? [{ path: 'dev/upload', element: <DevUploadPage /> }] : []),
      ...placeholderRoutes,
      { path: '403', element: <ForbiddenPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

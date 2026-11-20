import { lazy, type ReactNode } from 'react'
import type { RouteObject } from 'react-router'
import { OfficerLayout } from '@/shared/layout/OfficerLayout'
import { PlaceholderPage } from '@/shared/components/PlaceholderPage'
import { RequirePermission } from '@/shared/auth/RequirePermission'
import { ForbiddenPage, NotFoundPage } from '@/shared/pages/ErrorPages'
import { ALL_MENU_ITEMS } from './menu'

const DashboardPage = lazy(() => import('./pages/DashboardPage'))
const AuditLogPage = lazy(() => import('@/features/audit/pages/AuditLogPage'))
const UsersPage = lazy(() => import('@/features/users/pages/UsersPage'))
const UserCreatePage = lazy(() => import('@/features/users/pages/UserCreatePage'))
const UserDetailPage = lazy(() => import('@/features/users/pages/UserDetailPage'))
const RolesPage = lazy(() => import('@/features/roles/pages/RolesPage'))
const RoleEditorPage = lazy(() => import('@/features/roles/pages/RoleEditorPage'))
const SettingsHubPage = lazy(() => import('@/features/settings/pages/SettingsHubPage'))
const RulesPage = lazy(() => import('@/features/settings/pages/RulesPage'))
const FeesPage = lazy(() => import('@/features/settings/pages/FeesPage'))
const CalendarPage = lazy(() => import('@/features/settings/pages/CalendarPage'))
const GeographyPage = lazy(() => import('@/features/geo/pages/GeographyPage'))
const OfficesPage = lazy(() => import('@/features/offices/pages/OfficesPage'))
const LoginEventsPage = lazy(() => import('@/features/users/pages/LoginEventsPage'))
const DevUploadPage = lazy(() => import('@/features/files/pages/DevUploadPage'))

const placeholderRoutes: RouteObject[] = ALL_MENU_ITEMS.filter(
  (i) => i.path !== '/' && !i.ready,
).map((i) => ({
  path: i.path.slice(1),
  element: (
    <RequirePermission perm={i.permission}>
      <PlaceholderPage titleKey={`nav:item.${i.key}`} phase={i.phase} />
    </RequirePermission>
  ),
  handle: { titleKey: `nav:item.${i.key}` },
}))

function guarded(path: string, perm: string, element: ReactNode, titleKey: string): RouteObject {
  return {
    path,
    element: <RequirePermission perm={perm}>{element}</RequirePermission>,
    handle: { titleKey },
  }
}

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <OfficerLayout />,
    children: [
      { index: true, element: <DashboardPage />, handle: { titleKey: 'nav:item.dashboard' } },
      guarded('admin/audit', 'page.audit', <AuditLogPage />, 'nav:item.audit'),
      guarded('users', 'page.users', <UsersPage />, 'nav:item.users'),
      guarded('users/new', 'user.manage', <UserCreatePage />, 'iam:users.new'),
      guarded('users/:id', 'page.users', <UserDetailPage />, 'nav:item.users'),
      guarded('roles', 'page.roles', <RolesPage />, 'nav:item.roles'),
      guarded('roles/new', 'role.manage', <RoleEditorPage />, 'iam:roles.new'),
      guarded('roles/:id', 'page.roles', <RoleEditorPage />, 'nav:item.roles'),
      guarded('settings', 'page.settings', <SettingsHubPage />, 'nav:item.settings'),
      guarded('settings/rules', 'page.settings', <RulesPage />, 'settings:rules.title'),
      guarded('settings/fees', 'page.settings', <FeesPage />, 'settings:fees.title'),
      guarded('settings/calendar', 'page.settings', <CalendarPage />, 'settings:calendar.title'),
      guarded('settings/geography', 'page.settings', <GeographyPage />, 'nav:item.geography'),
      guarded('settings/offices', 'page.settings', <OfficesPage />, 'nav:item.offices'),
      guarded('login-events', 'audit.view', <LoginEventsPage />, 'nav:item.loginEvents'),
      // Development-only demo of the FileUpload component (not built into production bundles' routes)
      ...(import.meta.env.DEV ? [{ path: 'dev/upload', element: <DevUploadPage /> }] : []),
      ...placeholderRoutes,
      { path: '403', element: <ForbiddenPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

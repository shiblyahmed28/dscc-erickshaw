import { Outlet, type RouteObject } from 'react-router'
import { UiStyleSync } from '@/shared/style/UiStyleSync'
import { CallbackPage } from './CallbackPage'
import { PreferenceSync } from './PreferenceSync'
import { RequireAuth } from './RequireAuth'
import { SignedOutPage } from './SignedOutPage'

function Protected() {
  return (
    <RequireAuth>
      <PreferenceSync />
      <UiStyleSync />
      <Outlet />
    </RequireAuth>
  )
}

/** Wraps an app's routes: callback and signed-out pages are public, everything else needs a login. */
export function withAuth(routes: RouteObject[]): RouteObject[] {
  return [
    { path: '/auth/callback', element: <CallbackPage /> },
    { path: '/signed-out', element: <SignedOutPage /> },
    { element: <Protected />, children: routes },
  ]
}

import { lazy } from 'react'
import { Outlet, type RouteObject } from 'react-router'
import { CallbackPage } from '@/shared/auth/CallbackPage'
import { PreferenceSync } from '@/shared/auth/PreferenceSync'
import { RequireAuth } from '@/shared/auth/RequireAuth'
import { SignedOutPage } from '@/shared/auth/SignedOutPage'
import { CitizenLayout } from '@/shared/layout/CitizenLayout'
import { NotFoundPage } from '@/shared/pages/ErrorPages'

const LandingPage = lazy(() => import('./pages/LandingPage'))
const RegisterPage = lazy(() => import('./pages/RegisterPage'))
const HomePage = lazy(() => import('./pages/HomePage'))

function ProtectedArea() {
  return (
    <RequireAuth>
      <PreferenceSync />
      <Outlet />
    </RequireAuth>
  )
}

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <CitizenLayout />,
    children: [
      { index: true, element: <LandingPage /> },
      { path: 'register', element: <RegisterPage /> },
      { path: 'auth/callback', element: <CallbackPage fallback="/home" /> },
      { path: 'signed-out', element: <SignedOutPage /> },
      { element: <ProtectedArea />, children: [{ path: 'home', element: <HomePage /> }] },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

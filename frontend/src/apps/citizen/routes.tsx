import { lazy } from 'react'
import { Outlet, type RouteObject } from 'react-router'
import { ActAsGate } from '@/shared/actAs/ActAs'
import { CallbackPage } from '@/shared/auth/CallbackPage'
import { PreferenceSync } from '@/shared/auth/PreferenceSync'
import { RequireAuth } from '@/shared/auth/RequireAuth'
import { SignedOutPage } from '@/shared/auth/SignedOutPage'
import { CitizenNav } from '@/features/citizen/components/CitizenNav'
import { CitizenLayout } from '@/shared/layout/CitizenLayout'
import { NotFoundPage } from '@/shared/pages/ErrorPages'

const LandingPage = lazy(() => import('./pages/LandingPage'))
const RegisterPage = lazy(() => import('./pages/RegisterPage'))
const ForgotPasswordPage = lazy(() => import('./pages/ForgotPasswordPage'))
const SetPasswordPage = lazy(() => import('./pages/SetPasswordPage'))
const HomePage = lazy(() => import('./pages/HomePage'))
const ProfilePage = lazy(() => import('@/features/citizen/pages/ProfilePage'))
const ApplyPage = lazy(() => import('@/features/citizen/pages/ApplyPage'))
const ApplyWizardPage = lazy(() => import('@/features/citizen/pages/ApplyWizardPage'))
const ApplicationsPage = lazy(() => import('@/features/citizen/pages/ApplicationsPage'))
const ApplicationDetailPage = lazy(() => import('@/features/citizen/pages/ApplicationDetailPage'))
const CitizenDuesPage = lazy(() => import('@/features/finance/pages/CitizenDuesPage'))
const PayInvoicePage = lazy(() => import('@/features/finance/pages/PayInvoicePage'))
const PaymentReturnPage = lazy(() => import('@/features/finance/pages/PaymentReturnPage'))
const MyPaymentsPage = lazy(() => import('@/features/finance/pages/MyPaymentsPage'))
const NotificationsPage = lazy(() => import('@/features/notify/pages/NotificationsPage'))
const VehiclesPage = lazy(() => import('@/features/citizen/pages/VehiclesPage'))
const MyLicencesPage = lazy(() => import('@/features/licences/pages/MyLicencesPage'))

function ProtectedArea() {
  return (
    <RequireAuth>
      <PreferenceSync />
      <CitizenNav />
      <ActAsGate kind="citizen">
        <Outlet />
      </ActAsGate>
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
      { path: 'forgot-password', element: <ForgotPasswordPage /> },
      { path: 'set-password', element: <SetPasswordPage /> },
      { path: 'auth/callback', element: <CallbackPage fallback="/home" /> },
      { path: 'signed-out', element: <SignedOutPage /> },
      {
        element: <ProtectedArea />,
        children: [
          { path: 'home', element: <HomePage /> },
          { path: 'profile', element: <ProfilePage /> },
          { path: 'apply', element: <ApplyPage /> },
          { path: 'apply/:id', element: <ApplyWizardPage /> },
          { path: 'apply/:id/:step', element: <ApplyWizardPage /> },
          { path: 'applications', element: <ApplicationsPage /> },
          { path: 'applications/:id', element: <ApplicationDetailPage /> },
          { path: 'vehicles', element: <VehiclesPage /> },
          { path: 'licences', element: <MyLicencesPage /> },
          { path: 'dues', element: <CitizenDuesPage /> },
          { path: 'dues/:invoiceId/pay', element: <PayInvoicePage /> },
          { path: 'payments', element: <MyPaymentsPage /> },
          { path: 'payments/return', element: <PaymentReturnPage /> },
          { path: 'notifications', element: <NotificationsPage portal="citizen" /> },
        ],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

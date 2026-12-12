import { lazy } from 'react'
import { Outlet, type RouteObject } from 'react-router'
import { ActAsGate } from '@/shared/actAs/ActAs'
import { CallbackPage } from '@/shared/auth/CallbackPage'
import { PreferenceSync } from '@/shared/auth/PreferenceSync'
import { RequireAuth } from '@/shared/auth/RequireAuth'
import { SignedOutPage } from '@/shared/auth/SignedOutPage'
import { useUiStyle } from '@/shared/style/context'
import { UiStyleSync } from '@/shared/style/UiStyleSync'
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
const CitizenCasesPage = lazy(() => import('@/features/enforcement/pages/CitizenCasesPage'))
const PayInvoicePage = lazy(() => import('@/features/finance/pages/PayInvoicePage'))
const PaymentReturnPage = lazy(() => import('@/features/finance/pages/PaymentReturnPage'))
const MyPaymentsPage = lazy(() => import('@/features/finance/pages/MyPaymentsPage'))
const ReceiptVerifyPage = lazy(() => import('@/features/finance/pages/ReceiptVerifyPage'))
const NotificationsPage = lazy(() => import('@/features/notify/pages/NotificationsPage'))
const MyLicencesPage = lazy(() => import('@/features/licences/pages/MyLicencesPage'))
const MineTabPage = lazy(() => import('@/features/citizen/pages/MineTabPage'))
const ApplyChooserPage = lazy(() => import('@/features/licenceApps/pages/ApplyChooserPage'))
const LicenceApplicationPage = lazy(
  () => import('@/features/licenceApps/pages/LicenceApplicationPage'),
)

/** The five in-page tabs are the classic navigation. Poth has its own bar (pills, and tabs at the
 * foot of a phone) and nothi its ruled line of links, which a phone hides: so nothi keeps these
 * tabs on phones only, and poth not at all (X12 audit: three navigations on one page). */
function CitizenPageNav() {
  const { style } = useUiStyle()
  if (style === 'poth') return null
  if (style === 'nothi')
    return (
      <div className="min-[641px]:hidden">
        <CitizenNav />
      </div>
    )
  return <CitizenNav />
}

function ProtectedArea() {
  return (
    <RequireAuth>
      <PreferenceSync />
      <UiStyleSync />
      <CitizenPageNav />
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
      // X9.1 H.4 (3): the page a receipt's QR opens — {CITIZEN_BASE_URL}/citizen/receipt/<token>
      // (the router's basename supplies the /citizen). No login.
      { path: 'receipt/:token', element: <ReceiptVerifyPage /> },
      {
        element: <ProtectedArea />,
        children: [
          { path: 'home', element: <HomePage /> },
          { path: 'profile', element: <ProfilePage /> },
          // X3.2: the chooser; the e-rickshaw registration keeps its own page
          { path: 'apply', element: <ApplyChooserPage /> },
          { path: 'apply/erickshaw', element: <ApplyPage /> },
          { path: 'licence-applications/:id', element: <LicenceApplicationPage /> },
          { path: 'apply/:id', element: <ApplyWizardPage /> },
          { path: 'apply/:id/:step', element: <ApplyWizardPage /> },
          { path: 'applications', element: <ApplicationsPage /> },
          { path: 'applications/:id', element: <ApplicationDetailPage /> },
          // X3.2: "My vehicles and licences" in one tab
          { path: 'vehicles', element: <MineTabPage /> },
          { path: 'licences', element: <MyLicencesPage /> },
          { path: 'dues', element: <CitizenDuesPage /> },
          { path: 'cases', element: <CitizenCasesPage /> }, // X4.1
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

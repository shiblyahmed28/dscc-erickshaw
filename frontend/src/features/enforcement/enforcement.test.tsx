import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import common from '@/locales/bn/common.json'
import { renderWithProviders } from '@/test/utils'
import CaseDetailPage from './pages/CaseDetailPage'
import EnforcementPage from './pages/EnforcementPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))

vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const CASE = {
  id: 'c1',
  case_no: 'CASE-2026-000001',
  offence: { offence_code: 'R19-X', title_bn: 'সংকেত অমান্য', title_en: 'Signal' },
  subject_type: 'VEHICLE',
  status: 'FILED',
  fine_amount: '500.00',
  filed_at: '2026-11-30T10:00:00+06:00',
  resolved_at: null,
  resolution_note: '',
  invoice: { id: 'i1', invoice_no: 'INV-1', status: 'UNPAID', total: '500.00' },
  evidence: [],
  actions: [
    {
      action: 'suspend',
      label_bn: 'নিবন্ধন স্থগিত',
      label_en: 'Suspend registration',
      url: '/api/v1/fleet/registrations/r1/suspend/',
      case_id: 'c1',
    },
  ],
  is_closed: false,
}

function as(permissions: string[]) {
  mocks.me = {
    data: {
      id: 'officer',
      permissions,
      scopes: {},
      all_scope_codes: permissions,
      is_super_admin: false,
    },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path.startsWith('/enforcement/cases/?page='))
      return Promise.resolve({ results: [CASE], count: 30 })
    return Promise.resolve(CASE)
  })
})

function detail() {
  return renderWithProviders(
    <Routes>
      <Route path="/enforcement/:id" element={<CaseDetailPage />} />
    </Routes>,
    { route: '/enforcement/c1' },
  )
}

describe('enforcement screens', () => {
  it('shows the offence title and links each case to its page', async () => {
    as(['page.enforcement', 'case.manage'])
    renderWithProviders(<EnforcementPage />)
    expect(await screen.findByText('সংকেত অমান্য')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: CASE.case_no })).toHaveAttribute(
      'href',
      '/enforcement/c1',
    )
    // older cases are on the next page (X11)
    await userEvent.click(screen.getByRole('button', { name: common.table.next }))
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/cases/?page=2'))
  })

  it('withdraws a case with the note the officer typed', async () => {
    as(['page.enforcement', 'case.manage'])
    const user = userEvent.setup()
    detail()
    await user.click(await screen.findByRole('button', { name: common.enforcement.move.withdraw }))
    await user.type(screen.getByLabelText(common.confirm.reasonLabel), 'wrong vehicle')
    await user.click(screen.getByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/cases/c1/withdraw/', {
        method: 'POST',
        body: { resolution_note: 'wrong vehicle' },
      }),
    )
  })

  it('lets a read-only case.view user see the case without any move', async () => {
    as(['page.enforcement', 'case.view'])
    detail()
    expect(await screen.findByText(CASE.case_no)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: common.enforcement.move.settle })).toBeNull()
    expect(screen.queryByRole('button', { name: common.enforcement.move.withdraw })).toBeNull()
  })

  it('offers suspension only to someone who may suspend for a case', async () => {
    // X1.3: the plain suspend permission is not enough for a suspension because of a case
    as(['page.enforcement', 'case.manage', 'registration.suspend'])
    detail()
    await screen.findByRole('button', { name: common.enforcement.move.settle })
    expect(screen.queryByRole('button', { name: 'নিবন্ধন স্থগিত' })).not.toBeInTheDocument()
  })

  it('sends the suspension to the registration with the case', async () => {
    as(['page.enforcement', 'case.manage', 'registration.suspend_for_case'])
    const user = userEvent.setup()
    detail()
    await user.click(await screen.findByRole('button', { name: 'নিবন্ধন স্থগিত' }))
    await user.type(screen.getByLabelText(common.confirm.reasonLabel), 'dangerous driving')
    await user.click(screen.getByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/suspend/', {
        method: 'POST',
        body: { reason: 'dangerous driving', case_id: 'c1' },
      }),
    )
  })
})

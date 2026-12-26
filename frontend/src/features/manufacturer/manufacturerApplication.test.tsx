import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import finance from '@/locales/bn/finance.json'
import licences from '@/locales/bn/licences.json'
import manufacturer from '@/locales/bn/manufacturer.json'
import { renderWithProviders } from '@/test/utils'
import ManufacturerApplicationPage from './pages/ManufacturerApplicationPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn(), me: { data: undefined as unknown } }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const URL = '/manufacturing/portal/applications/a1/'

const APP = (over: Record<string, unknown> = {}) => ({
  id: 'a1',
  type: 'MODEL_APPROVAL',
  model_change: 'QUOTA_INCREASE',
  application_no: '',
  state: 'DRAFT',
  state_label: { bn: 'খসড়া', en: 'Draft' },
  next_action: { bn: 'ফর্ম পূরণ করুন', en: 'Fill the form' },
  form_open: true,
  can_withdraw: true,
  sections: {},
  documents: [],
  required_documents: [],
  invoices: [],
  history: [],
  licence: null,
  company: {
    name_bn: 'একমি',
    name_en: 'Acme',
    licence_no: 'MFL-1',
    target: {
      licence_no: 'MDL-1',
      model: { bn: 'রাইডার', en: 'Rider' },
      quota_total: 20,
      quota_used: 5,
    },
  },
  ...over,
})

function show(
  app: unknown,
  permissions = ['page.manufacturer', 'manufacturer.apply'],
  search = '',
) {
  mocks.me = { data: { permissions, scopes: {}, all_scope_codes: permissions } }
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url.endsWith('pay-channels/'))
      return Promise.resolve({ channels: [{ code: 'BKASH', name_bn: 'বিকাশ', name_en: 'bKash' }] })
    if (url.endsWith('/pay/'))
      return Promise.resolve({ payment_no: 'P1', redirect_url: '', instructions: 'ok' })
    return Promise.resolve(app)
  })
  renderWithProviders(
    <Routes>
      <Route path="/manufacturer/applications/:id" element={<ManufacturerApplicationPage />} />
    </Routes>,
    { route: `/manufacturer/applications/a1${search}` },
  )
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('Company application page (X5.3)', () => {
  it('says how the payment ended and which licence is renewed (walk 2026-12-26)', async () => {
    show(
      APP({
        type: 'LICENCE_RENEWAL',
        model_change: '',
        form_open: false,
        licence: { id: 'l1', licence_no: 'MFL-1', status: 'EXPIRED', valid_until: '2026-12-18' },
        invoices: [
          {
            id: 'i1',
            invoice_no: 'INV-1',
            status: 'UNPAID',
            total: '28750.00',
            codes: [],
            last_payment: { payment_no: 'P9', status: 'CANCELLED' },
          },
        ],
      }),
      undefined,
      '?payment=P9',
    )
    expect(await screen.findByText(finance.pay.return.CANCELLED.title)).toBeInTheDocument()
    expect(screen.getByText('MFL-1')).toBeInTheDocument()
    // nothing happened yet: no heading over an empty history
    expect(screen.queryByText(licences.apps.app.history)).toBeNull()
  })

  it('says so when no paper is needed', async () => {
    show(APP({ type: 'LICENCE_RENEWAL', model_change: '' }))
    expect(await screen.findByText(licences.apps.app.noDocuments)).toBeInTheDocument()
  })

  it('saves the larger quota asked for through the portal API', async () => {
    show(APP())
    await userEvent.type(
      await screen.findByLabelText(manufacturer.application.field.requested),
      '10',
    )
    expect(screen.getByRole('button', { name: licences.apps.app.submit })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: manufacturer.application.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(`${URL}form/`, {
        method: 'PUT',
        body: { sections: { quota: { requested: '10' } } },
      }),
    )
  })

  it('pays the open fee online', async () => {
    show(
      APP({
        state: 'APP_FEE_DUE',
        form_open: false,
        invoices: [{ id: 'i1', invoice_no: 'INV-1', total: '500.00', status: 'UNPAID' }],
      }),
    )
    await userEvent.click(await screen.findByRole('button', { name: /বিকাশ/ }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(`${URL}pay/`, {
        method: 'POST',
        body: { channel: 'BKASH' },
      }),
    )
  })

  it('a company user without the right to apply only reads', async () => {
    show(APP(), ['page.manufacturer'])
    await screen.findByText(/রাইডার/)
    expect(screen.queryByRole('button', { name: licences.apps.app.submit })).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: licences.apps.app.withdraw }),
    ).not.toBeInTheDocument()
  })
})

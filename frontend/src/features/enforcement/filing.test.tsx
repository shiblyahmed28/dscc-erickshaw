import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import citizen from '@/locales/bn/citizen.json'
import common from '@/locales/bn/common.json'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import CitizenCasesPage from './pages/CitizenCasesPage'
import FileCasePage from './pages/FileCasePage'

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

const OPTIONS = {
  offences: [
    {
      offence_code: 'R19-X',
      title_bn: 'সংকেত অমান্য',
      title_en: 'Signal',
      fine_amount: '500.00',
      repeat_amount: '1000.00',
    },
  ],
  divisions: [{ id: 'd1', name_bn: 'ওয়ারী', name_en: 'Wari' }],
  wards: [{ id: 'w1', number: 7, name_bn: 'ওয়ার্ড ৭', name_en: 'Ward 7', division_id: 'd1' }],
}

const PREVIEW = {
  subject: {
    subject_type: 'VEHICLE',
    subject_id: 'v1',
    label: { bn: 'ঢাকা-গ-০০০১', en: 'DHAKA-GA-0001' },
  },
  payer: { id: 'p1', name_bn: 'রহিম', name_en: 'Rahim', nid: '1987654321', mobile: '01711000000' },
  payer_role: 'OWNER',
  informed_owner: null,
  identified_driver: null,
  drivers: [],
  driver_pays_when_identified: false,
  fines: [],
  total: '0.00',
}

beforeEach(() => {
  mocks.me = {
    data: {
      id: 'officer',
      permissions: ['violation.record'],
      scopes: {},
      all_scope_codes: ['violation.record'],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockReset()
})

describe('filing a case', () => {
  beforeEach(() => {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/enforcement/cases/options/') return Promise.resolve(OPTIONS)
      if (path === '/enforcement/cases/preview/') return Promise.resolve(PREVIEW)
      if (path === '/enforcement/cases/file/')
        return Promise.resolve({
          cases: [
            {
              id: 'c1',
              case_no: 'CASE-2026-000009',
              offence: OPTIONS.offences[0],
              fine_amount: '500.00',
            },
          ],
        })
      return Promise.reject(new Error(path))
    })
  })

  it('shows the payer in full before saving and files with an idempotency key', async () => {
    const user = userEvent.setup()
    renderWithProviders(<FileCasePage />, { route: '/enforcement/new?subject=VEHICLE&id=v1' })
    expect(await screen.findByText('রহিম')).toBeInTheDocument()
    expect(screen.getByText('1987654321')).toBeInTheDocument()

    const submit = screen.getByRole('button', { name: common.enforcement.file.submit })
    expect(submit).toBeDisabled()
    await user.click(screen.getByRole('checkbox', { name: /সংকেত অমান্য/ }))
    await user.type(screen.getByLabelText(common.enforcement.place), 'গুলিস্তান')
    // the ward brings its police division with it
    await user.selectOptions(screen.getByLabelText(common.enforcement.ward), 'w1')
    await waitFor(() => expect(submit).toBeEnabled())
    await user.click(submit)

    expect(await screen.findByText('CASE-2026-000009')).toBeInTheDocument()
    const [, init] = mocks.apiFetch.mock.calls.find(([p]) => p === '/enforcement/cases/file/')!
    expect(init.headers['Idempotency-Key']).toBeTruthy()
    expect(init.body).toMatchObject({
      subject_type: 'VEHICLE',
      subject_id: 'v1',
      offence_codes: ['R19-X'],
      police_division_id: 'd1',
      ward_id: 'w1',
      place: 'গুলিস্তান',
      driver_profile_id: null,
    })
  })

  it('shows the earlier case of the same incident and files only after a confirmation', async () => {
    const user = userEvent.setup()
    const answer = mocks.apiFetch.getMockImplementation()!
    mocks.apiFetch.mockImplementation((path: string, init?: { body?: Record<string, unknown> }) =>
      path === '/enforcement/cases/file/' && !init?.body?.confirm_duplicate
        ? Promise.reject(
            new ApiError({
              status: 409,
              type: 'conflict',
              code: 'CASE_POSSIBLE_DUPLICATE',
              messageBn: 'মামলা আগেই দেওয়া হয়েছে: CASE-2026-000008',
              messageEn: 'Already filed: CASE-2026-000008',
            }),
          )
        : answer(path, init),
    )
    renderWithProviders(<FileCasePage />, { route: '/enforcement/new?subject=VEHICLE&id=v1' })
    await user.click(await screen.findByRole('checkbox', { name: /সংকেত অমান্য/ }))
    await user.type(screen.getByLabelText(common.enforcement.place), 'গুলিস্তান')
    await user.selectOptions(screen.getByLabelText(common.enforcement.ward), 'w1')
    const submit = screen.getByRole('button', { name: common.enforcement.file.submit })
    await waitFor(() => expect(submit).toBeEnabled())
    await user.click(submit)
    expect(await screen.findByRole('dialog')).toHaveTextContent('CASE-2026-000008')
    const sent = () => mocks.apiFetch.mock.calls.filter(([p]) => p === '/enforcement/cases/file/')
    expect(sent()).toHaveLength(1) // nothing was filed behind the officer's back
    await user.click(screen.getByRole('button', { name: common.enforcement.file.duplicateConfirm }))
    expect(await screen.findByText('CASE-2026-000009')).toBeInTheDocument()
    expect(sent()).toHaveLength(2)
  })

  it('keeps the same key when the answer was lost, so a second tap files nothing twice', async () => {
    const user = userEvent.setup()
    const answer = mocks.apiFetch.getMockImplementation()!
    mocks.apiFetch.mockImplementation((path: string, init?: unknown) =>
      path === '/enforcement/cases/file/'
        ? Promise.reject(new Error('network'))
        : answer(path, init),
    )
    renderWithProviders(<FileCasePage />, { route: '/enforcement/new?subject=VEHICLE&id=v1' })
    await user.click(await screen.findByRole('checkbox', { name: /সংকেত অমান্য/ }))
    await user.type(screen.getByLabelText(common.enforcement.place), 'গুলিস্তান')
    await user.selectOptions(screen.getByLabelText(common.enforcement.ward), 'w1')
    const submit = screen.getByRole('button', { name: common.enforcement.file.submit })
    const sent = () => mocks.apiFetch.mock.calls.filter(([p]) => p === '/enforcement/cases/file/')
    await waitFor(() => expect(submit).toBeEnabled())
    await user.click(submit)
    await waitFor(() => expect(sent()).toHaveLength(1))
    await waitFor(() => expect(submit).toBeEnabled())
    await user.click(submit)
    await waitFor(() => expect(sent()).toHaveLength(2))
    const [first, second] = sent().map(([, init]) => init.headers['Idempotency-Key'])
    expect(second).toBe(first)
  })

  it('searches with a POST so that a NID never reaches a URL', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValue({ results: [] })
    renderWithProviders(<FileCasePage />, { route: '/enforcement/new' })
    await user.click(screen.getByRole('checkbox', { name: common.enforcement.file.byNid }))
    await user.type(screen.getByRole('textbox'), '1987654321')
    await user.click(screen.getByRole('button', { name: common.enforcement.file.find }))
    expect(await screen.findByText(common.enforcement.file.nothing)).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/cases/search/', {
      method: 'POST',
      body: { q: '1987654321', by_nid: true },
    })
    expect(window.location.href).not.toContain('1987654321')
  })
})

const MINE = {
  case_no: 'CASE-2026-000001',
  offence_bn: 'সংকেত অমান্য',
  offence_en: 'Signal',
  status: 'FILED',
  subject_type: 'VEHICLE',
  plate_bn: 'ঢাকা-গ-০০০১',
  plate_en: 'DHAKA-GA-0001',
  licence_no: '',
  place: 'গুলিস্তান',
  occurred_at: null,
  filed_at: '2026-12-01T10:00:00+06:00',
  fine_amount: '500.00',
  i_pay: true,
  payer_role: 'OWNER',
  payer_name_bn: '',
  payer_name_en: '',
  invoice: {
    id: 'i1',
    invoice_no: 'INV-1',
    status: 'UNPAID',
    total: '500.00',
    balance: '500.00',
    due_date: '2026-12-08',
    is_overdue: false,
    can_pay: true,
  },
  receipts: [],
}

describe('the citizen page of cases and fines', () => {
  it('offers the payer the payment page', async () => {
    mocks.apiFetch.mockResolvedValue([MINE])
    renderWithProviders(<CitizenCasesPage />, { route: '/cases' })
    expect(await screen.findByRole('link', { name: citizen.cases.pay })).toHaveAttribute(
      'href',
      '/dues/i1/pay',
    )
  })

  it('only informs somebody who does not pay, naming the payer to the owner', async () => {
    mocks.apiFetch.mockResolvedValue([
      { ...MINE, i_pay: false, invoice: null, payer_name_bn: 'করিম', payer_name_en: 'Karim' },
    ])
    renderWithProviders(<CitizenCasesPage />, { route: '/cases' })
    expect(
      await screen.findByText(citizen.cases.paidBy.replace('{{name}}', 'করিম')),
    ).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: citizen.cases.pay })).not.toBeInTheDocument()
  })
})

import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import common from '@/locales/bn/common.json'
import i18n from '@/shared/i18n'
import { renderWithProviders } from '@/test/utils'
import { EnforcementHistory } from './components/EnforcementHistory'
import AccidentDetailPage from './pages/AccidentDetailPage'
import AccidentFormPage from './pages/AccidentFormPage'
import AccidentsPage from './pages/AccidentsPage'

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

const OPTIONS = {
  offences: [],
  divisions: [{ id: 'd1', name_bn: 'ওয়ারী', name_en: 'Wari' }],
  wards: [],
}

const ACCIDENT = {
  id: 'a1',
  accident_no: 'ACC-2026-000001',
  accident_date: '2026-12-01',
  accident_time: null,
  police_station: '',
  ward_number: null,
  location_bn: 'গুলিস্তান',
  location_en: 'Gulistan',
  description_bn: '',
  description_en: '',
  status: 'REPORTED',
  vehicles: [],
  people: [],
  files: [],
  injured_count: 0,
  moves: ['UNDER_INVESTIGATION'],
  reported_by_name: 'Officer',
  reported_at: '2026-12-01T10:00:00+06:00',
  resolved_at: null,
  resolved_by_name: '',
  resolution_note: '',
  is_closed: false,
}

beforeEach(() => {
  as(['accident.record', 'accident.manage', 'case.manage'])
  mocks.apiFetch.mockReset()
})

describe('recording an accident', () => {
  it('needs somebody involved and sends the vehicles and people', async () => {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/enforcement/accidents/options/') return Promise.resolve(OPTIONS)
      if (path === '/enforcement/accidents/') return Promise.resolve(ACCIDENT)
      return Promise.reject(new Error(path))
    })
    const user = userEvent.setup()
    renderWithProviders(<AccidentFormPage />, { route: '/enforcement/accidents/new' })
    const save = await screen.findByRole('button', { name: common.enforcement.accident.save })
    await user.type(screen.getByLabelText(common.enforcement.accident.placeBn), 'গুলিস্তান')
    expect(save).toBeDisabled()
    await user.type(screen.getByLabelText(common.enforcement.accident.otherVehicle), 'একটি বাস')
    await user.click(screen.getByRole('button', { name: common.enforcement.accident.addVehicle }))
    await user.click(screen.getByRole('button', { name: common.enforcement.accident.addPerson }))
    // an unnamed person keeps the button off
    expect(save).toBeDisabled()
    await user.type(screen.getByLabelText(common.enforcement.accident.name), 'রিনা')
    await waitFor(() => expect(save).toBeEnabled())
    await user.click(save)
    await waitFor(() =>
      expect(mocks.apiFetch.mock.calls.some(([p]) => p === '/enforcement/accidents/')).toBe(true),
    )
    const [, init] = mocks.apiFetch.mock.calls.find(([p]) => p === '/enforcement/accidents/')!
    expect(init.headers['Idempotency-Key']).toBeTruthy()
    expect(init.body).toMatchObject({
      police_division_id: 'd1',
      location_bn: 'গুলিস্তান',
      location_en: 'গুলিস্তান',
      vehicles: [{ vehicle_id: null, description: 'একটি বাস' }],
      people: [{ name: 'রিনা', role: 'PEDESTRIAN', injury: 'NONE' }],
    })
  })

  it('moves to the next status with the reason typed', async () => {
    mocks.apiFetch.mockResolvedValue(ACCIDENT)
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/enforcement/accidents/:id" element={<AccidentDetailPage />} />
      </Routes>,
      { route: '/enforcement/accidents/a1' },
    )
    const label = common.enforcement.accident.move.UNDER_INVESTIGATION
    await user.click(await screen.findByRole('button', { name: label }))
    await user.type(screen.getByLabelText(common.confirm.reasonLabel), 'তদন্ত')
    await user.click(screen.getByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/accidents/a1/status/', {
        method: 'POST',
        body: { status: 'UNDER_INVESTIGATION', note: 'তদন্ত' },
      }),
    )
  })
})

describe('the accident list and detail (X4 audit)', () => {
  it('pages through more accidents than one page holds', async () => {
    mocks.apiFetch.mockImplementation((path: string) =>
      Promise.resolve({
        results: [{ ...ACCIDENT, accident_no: path.endsWith('=2') ? 'ACC-PAGE-2' : 'ACC-PAGE-1' }],
        count: 26,
        next: path.endsWith('=2') ? null : 'next',
      }),
    )
    const user = userEvent.setup()
    renderWithProviders(<AccidentsPage />, { route: '/enforcement/accidents' })
    expect(await screen.findByRole('link', { name: 'ACC-PAGE-1' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: common.table.next }))
    expect(await screen.findByRole('link', { name: 'ACC-PAGE-2' })).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/accidents/?page=2')
  })

  it('shows a description typed in the other language rather than nothing', async () => {
    await i18n.changeLanguage('en')
    mocks.apiFetch.mockResolvedValue({ ...ACCIDENT, description_bn: 'ধাক্কা লেগেছে' })
    renderWithProviders(
      <Routes>
        <Route path="/enforcement/accidents/:id" element={<AccidentDetailPage />} />
      </Routes>,
      { route: '/enforcement/accidents/a1' },
    )
    expect(await screen.findByText('ধাক্কা লেগেছে')).toBeInTheDocument()
    await i18n.changeLanguage('bn')
  })
})

describe('the history panel', () => {
  const history = {
    cases: [
      {
        id: 'c1',
        case_no: 'CASE-2026-000001',
        on: '2026-12-01',
        offence_bn: 'অতিরিক্ত গতি',
        offence_en: 'Over speeding',
        amount: '1000.00',
        status: 'FILED',
        invoice_status: 'UNPAID',
        balance: '1000.00',
      },
    ],
    accidents: [
      {
        id: 'a1',
        accident_no: 'ACC-2026-000001',
        on: '2026-12-01',
        place_bn: 'গুলিস্তান',
        place_en: 'Gulistan',
        status: 'REPORTED',
      },
    ],
    case_count: 1,
    accident_count: 1,
    unpaid_total: '1000.00',
  }

  it('links each case and accident and asks for this vehicle only', async () => {
    mocks.apiFetch.mockResolvedValue(history)
    renderWithProviders(<EnforcementHistory subject={{ vehicle: 'v1' }} />)
    expect(await screen.findByRole('link', { name: 'CASE-2026-000001' })).toHaveAttribute(
      'href',
      '/enforcement/c1',
    )
    expect(screen.getByRole('link', { name: 'ACC-2026-000001' })).toHaveAttribute(
      'href',
      '/enforcement/accidents/a1',
    )
    expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/history/?vehicle=v1')
  })

  it('is not shown, and asks nothing, without a right to read the records', () => {
    as(['page.vehicles'])
    const { container } = renderWithProviders(<EnforcementHistory subject={{ person: 'p1' }} />)
    expect(container).toBeEmptyDOMElement()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })
})

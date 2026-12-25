import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import common from '@/locales/bn/common.json'
import lic from '@/locales/bn/licences.json'
import { renderWithProviders } from '@/test/utils'
import LicenceProfilePage from './pages/LicenceProfilePage'
import LicencesPage from './pages/LicencesPage'
import MyLicencesPage from './pages/MyLicencesPage'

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

const ROW = {
  id: 'l1',
  kind: 'DRIVING',
  kind_label: { bn: 'ই-রিকশা ড্রাইভিং লাইসেন্স', en: 'E-rickshaw Driving Licence' },
  licence_no: 'DSCC-DL-2026-000123',
  status: 'ACTIVE',
  status_reason: '',
  valid_from: '2026-12-02',
  valid_until: '2031-12-01',
  issued_at: '2026-12-02T10:00:00+06:00',
  holder: { bn: 'সালমা খাতুন', en: 'SALMA KHATUN' },
  subject: { bn: '', en: '' },
  valid_now: true,
  has_pdf: true,
  renewal: { can_start: false, application_id: null, application_no: '' },
  quota_total: null,
  quota_used: 0,
  ward: null,
  ward_name: null,
  organisation: null,
  holder_person: 'p1',
}

const DETAIL = {
  ...ROW,
  person: {
    id: 'p1',
    name_bn: 'সালমা খাতুন',
    name_en: 'SALMA KHATUN',
    mobile: '01812345678',
    email: 'salma@example.com',
    nid: '1987654321',
  },
  parent: null,
  parent_no: '',
  issued_by_name: 'কর্মকর্তা',
  source_application: null,
  source_application_no: '',
  status_changed_at: null,
  events: [
    {
      id: 'e1',
      type: 'ISSUED',
      at: '2026-12-02T10:00:00+06:00',
      reason: '',
      data: {},
      actor_name: 'কর্মকর্তা',
    },
  ],
  qr: 'data:image/svg+xml;base64,PHN2Zy8+',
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
    if (path.startsWith('/licensing/licences/?'))
      return Promise.resolve({ results: [ROW], count: 1 })
    if (path === '/geo/wards/') return Promise.resolve([])
    if (path === '/citizen/licences/') return Promise.resolve([ROW])
    return Promise.resolve(DETAIL)
  })
})

function profile() {
  return renderWithProviders(
    <Routes>
      <Route path="/licences/:id" element={<LicenceProfilePage />} />
    </Routes>,
    { route: '/licences/l1' },
  )
}

describe('licence screens (X3.1)', () => {
  it('tells the holder why the licence is suspended', async () => {
    mocks.apiFetch.mockResolvedValue([
      { ...ROW, status: 'SUSPENDED', status_reason: 'অগ্নিনির্বাপক যন্ত্রের মেয়াদ শেষ' },
    ])
    renderWithProviders(<MyLicencesPage />)
    expect(await screen.findByText(/অগ্নিনির্বাপক যন্ত্রের মেয়াদ শেষ/)).toBeInTheDocument()
  })

  it('lists licences, links each to its profile and filters by kind', async () => {
    as(['page.licences'])
    const user = userEvent.setup()
    renderWithProviders(<LicencesPage />)
    expect(await screen.findByRole('link', { name: ROW.licence_no })).toHaveAttribute(
      'href',
      '/licences/l1',
    )
    expect(screen.getByText('সালমা খাতুন')).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText(lic.filters.kind), 'GARAGE')
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/licences/?kind=GARAGE&page=1'),
    )
  })

  it('shows the holder in full, the QR and the history', async () => {
    as(['page.licences'])
    profile()
    expect(await screen.findByText('1987654321')).toBeInTheDocument()
    expect(screen.getByText('01812345678')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: lic.qr })).toBeInTheDocument()
    const history = screen.getByRole('heading', { name: lic.history }).parentElement as HTMLElement
    expect(within(history).getByText(lic.events.ISSUED)).toBeInTheDocument()
  })

  it('offers only the actions the officer holds and sends the reason', async () => {
    as(['page.licences', 'licence.suspend'])
    const user = userEvent.setup()
    profile()
    await user.click(await screen.findByRole('button', { name: lic.action.suspend }))
    expect(screen.queryByRole('button', { name: lic.action.cancel })).toBeNull()
    await user.type(screen.getByLabelText(common.confirm.reasonLabel), 'medical check due')
    await user.click(screen.getByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/licences/l1/suspend/', {
        method: 'POST',
        body: { reason: 'medical check due' },
      }),
    )
  })

  it('does not offer reinstate on an active licence', async () => {
    as(['page.licences', 'licence.reinstate', 'licence.suspend', 'licence.cancel'])
    profile()
    await screen.findByRole('button', { name: lic.action.suspend })
    expect(screen.getByRole('button', { name: lic.action.cancel })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: lic.action.reinstate })).toBeNull()
  })

  it('starts a renewal when the server offers it, and follows an open one (B-074)', async () => {
    const user = userEvent.setup()
    const open = { can_start: false, application_id: 'a9', application_no: 'LRN-2026-000009' }
    const rows = [
      { ...ROW, renewal: { ...ROW.renewal, can_start: true } },
      { ...ROW, id: 'l2', licence_no: 'DSCC-GL-2026-000002', renewal: open },
      { ...ROW, id: 'l3', licence_no: 'DSCC-GL-2026-000003' },
    ]
    mocks.apiFetch.mockImplementation((_: string, init?: { method?: string }) =>
      Promise.resolve(init?.method === 'POST' ? { id: 'a1' } : rows),
    )
    renderWithProviders(<MyLicencesPage />)
    expect(await screen.findByRole('link', { name: /LRN-2026-000009/ })).toHaveAttribute(
      'href',
      '/licence-applications/a9',
    )
    // one button only: the third licence is not due yet
    await user.click(screen.getByRole('button', { name: lic.mine.renew }))
    expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/licence-applications/', {
      method: 'POST',
      body: { type: 'LICENCE_RENEWAL', renews: 'l1' },
    })
  })

  it('shows the citizen their own licences with a PDF button', async () => {
    renderWithProviders(<MyLicencesPage />)
    expect(await screen.findByText(ROW.licence_no)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: lic.mine.title })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: lic.mine.pdf })).toBeInTheDocument()
  })
})

describe('the driving licence shows its learner permit (X6.3, ADR-X54)', () => {
  const PERMIT = {
    id: 'lp1',
    licence_no: 'DSCC-LR-2026-000045',
    status: 'CLOSED',
    status_reason: 'DL_SUPERSEDED_BY_DRIVING_LICENCE',
    valid_from: '2026-08-01',
    valid_until: '2026-10-30',
  }

  it('shows the closed permit on the driving licence page', async () => {
    as(['page.licences'])
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/licensing/licences/l1/')
        return Promise.resolve({ ...DETAIL, learner_permit: PERMIT })
      return Promise.resolve(DETAIL)
    })
    profile()
    const section = await screen.findByRole('heading', { name: lic.permit.title })
    const box = section.parentElement as HTMLElement
    expect(within(box).getByText(PERMIT.licence_no)).toBeInTheDocument()
    expect(within(box).getByText(lic.statuses.CLOSED)).toBeInTheDocument()
    expect(within(box).getByText(lic.permit.closedBy)).toBeInTheDocument()
  })

  it('shows no permit section when the licence has no permit', async () => {
    as(['page.licences'])
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/licensing/licences/l1/')
        return Promise.resolve({ ...DETAIL, learner_permit: null })
      return Promise.resolve(DETAIL)
    })
    profile()
    await screen.findByText('1987654321')
    expect(screen.queryByRole('heading', { name: lic.permit.title })).toBeNull()
  })
})

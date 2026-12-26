import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import LicenceAppReviewPage from '@/features/licenceApps/pages/LicenceAppReviewPage'
import LicenceApplicationPage from '@/features/licenceApps/pages/LicenceApplicationPage'
import gar from '@/locales/bn/garage.json'
import { toast } from 'sonner'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import GarageCounterPage from './pages/GarageCounterPage'
import { WAITING_TRACKER } from '@/test/tracker'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))

vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

// Leaflet needs a real map container: a button stands for a click on the map
vi.mock('@/shared/map/LocationPicker', () => ({
  LocationPicker: ({ onChange }: { onChange: (p: { lat: number; lon: number }) => void }) => (
    <button type="button" onClick={() => onChange({ lat: 23.72, lon: 90.41 })}>
      pick on the map
    </button>
  ),
}))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const OPTIONS = {
  charger_types: ['AC', 'DC'],
  ownership_bases: ['OWN', 'RENT'],
  required_documents: ['nid_copy', 'trade_licence', 'premises_deed'],
  optional_documents: [],
  documents_of_wants: {
    wants_garage: ['nid_copy', 'trade_licence', 'premises_deed', 'fire_safety'],
    wants_charging: ['nid_copy', 'trade_licence', 'premises_deed', 'electricity_meter'],
  },
  sections: ['request', 'premises', 'garage', 'charging', 'safety'],
  sections_of_wants: {
    wants_garage: ['request', 'premises', 'garage', 'safety'],
    wants_charging: ['request', 'premises', 'charging', 'safety'],
  },
  limits: {},
}

const GARAGE = {
  id: 'g1',
  type: 'GARAGE_LICENCE',
  application_no: 'GLA-2026-000001',
  state: 'FORM_OPEN',
  state_label: { bn: 'ফরম খোলা', en: 'Form open' },
  next_action: { bn: 'ফরম পূরণ করুন।', en: 'Fill the form.' },
  created_at: '2026-12-04T10:00:00+06:00',
  submitted_at: null,
  form_open: true,
  can_withdraw: true,
  sections: {},
  licence_kind: 'GARAGE',
  invoices: [],
  required_documents: [],
  documents: [],
  history: [],
  licence: null,
}

const STAFF = {
  ...GARAGE,
  state: 'UNDER_VERIFICATION',
  form_open: false,
  sections: {
    request: { wants_garage: true, wants_charging: false },
    premises: { name_bn: 'ধানমন্ডি গ্যারেজ', ward_name_bn: 'ওয়ার্ড ১৫' },
    garage: { capacity: 12, trade_licence_no: 'TL-1' },
  },
  applicant: {
    id: 'p1',
    name_bn: 'রুবিনা ইয়াসমিন',
    name_en: 'RUBINA YASMIN',
    nid: '1987654321',
    mobile: '01911002233',
    email: '',
    address: 'ধানমন্ডি',
  },
  task: { id: 't1', step_bn: 'তথ্য ও নথি যাচাই', step_en: 'Verification', allow_reject: true },
}

const VERIFICATION = {
  applicant: {
    name_bn: 'রুবিনা ইয়াসমিন',
    name_en: 'RUBINA YASMIN',
    mobile: '01911002233',
    email: '',
    nid: '1987654321',
    date_of_birth: '1990-01-01',
  },
  wants: { garage: true, charging: false },
  form: { garage: { capacity: 12 } },
  documents: [],
  nid_check: { result: 'MATCHED', matched: ['name_bn'], mismatched: [], checked_at: '2026-12-04' },
  missing_documents: [],
  flags: [],
}

const COUNTER = {
  ...GARAGE,
  application_no: 'GLA-2026-000002',
  state: 'APP_FEE_DUE',
  form_open: true,
  invoices: [
    {
      id: 'i1',
      invoice_no: 'INV-2026-000011',
      status: 'UNPAID',
      total: '500.00',
      codes: ['GAR_APP'],
    },
  ],
  required_documents: [
    { key: 'nid_copy', doc_type: 'NID_COPY', required: true, missing: true },
    { key: 'trade_licence', doc_type: 'TRADE_LICENCE', required: true, missing: true },
    { key: 'premises_deed', doc_type: 'PREMISES_DEED', required: true, missing: true },
    { key: 'fire_safety', doc_type: 'FIRE_SAFETY', required: true, missing: true },
  ],
}

function as(permissions: string[]) {
  mocks.me = {
    data: { id: 'u', permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path.endsWith('/tracker/')) return Promise.resolve(WAITING_TRACKER)
    if (path.startsWith('/garage/citizen/options/')) return Promise.resolve(OPTIONS)
    if (path.startsWith('/garage/options/')) return Promise.resolve(OPTIONS)
    if (path.startsWith('/garage/verification/')) return Promise.resolve(VERIFICATION)
    if (path.startsWith('/workflow/licence-applications/')) return Promise.resolve(STAFF)
    if (path.startsWith('/garage/counter/applications/')) return Promise.resolve(COUNTER)
    if (path.includes('/payments') || path.includes('/invoices')) return Promise.resolve([])
    // the list endpoints of the review panels (appointments, checklists, committees)
    if (path.startsWith('/licensing/') || path.startsWith('/workflow/checklist'))
      return Promise.resolve([])
    return Promise.resolve(GARAGE)
  })
})

describe('the garage and charging point licence application (X7.1)', () => {
  it('shows the applicant the sections, and only the ones the ticks ask for', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/g1' },
    )
    expect(
      await screen.findByRole('form', { name: gar.application.section.request }),
    ).toBeInTheDocument()
    expect(screen.getByRole('form', { name: gar.application.section.premises })).toBeInTheDocument()
    // neither tick is on yet, so the garage and the charging parts are not asked for
    expect(screen.queryByRole('form', { name: gar.application.section.garage })).toBeNull()
    expect(screen.queryByRole('form', { name: gar.application.section.charging })).toBeNull()
    // the safety part is always asked for
    expect(screen.getByRole('form', { name: gar.application.section.safety })).toBeInTheDocument()
  })

  it('asks for the garage part once the garage tick is on', async () => {
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/g1' },
    )
    const request = await screen.findByRole('form', { name: gar.application.section.request })
    await user.click(within(request).getByLabelText(gar.application.field.wants_garage))
    expect(
      await screen.findByRole('form', { name: gar.application.section.garage }),
    ).toBeInTheDocument()
  })

  it('asks for the meter number once a legal connection is ticked (X11, I-45)', async () => {
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/g1' },
    )
    const request = await screen.findByRole('form', { name: gar.application.section.request })
    await user.click(within(request).getByLabelText(gar.application.field.wants_charging))
    const field = gar.application.field
    const optional = `(${gar.application.optional})`
    expect(await screen.findByLabelText(`${field.electricity_meter_no} ${optional}`)).toBeVisible()
    await user.click(screen.getByLabelText(field.has_electricity_connection))
    expect(screen.getByLabelText(field.electricity_meter_no)).toBeVisible()
    expect(screen.getByLabelText(`${field.government_approval_no} ${optional}`)).toBeInTheDocument()
  })

  it('takes the place from the map and leaves the ward to the server (B-150)', async () => {
    const premises = { lat: 23.7, lon: 90.4, ward_id: 'w1', ward_name_bn: 'ওয়ার্ড ২৫' }
    const saved = { ...GARAGE, sections: { premises } }
    const usual = mocks.apiFetch.getMockImplementation()!
    mocks.apiFetch.mockImplementation((path: string, init?: { method?: string }) => {
      if (init?.method === 'PUT')
        return Promise.reject(
          new ApiError({
            status: 422,
            type: 'business_rule',
            code: 'GAR_FORM_INVALID',
            messageBn: 'ফরমের কিছু তথ্য সঠিক নয়।',
            messageEn: 'Some details are not valid.',
            data: { fields: ['premises.lat', 'premises.lon'] },
          }),
        )
      return path === '/citizen/licence-applications/g1/' ? Promise.resolve(saved) : usual(path)
    })
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/g1' },
    )
    const form = await screen.findByRole('form', { name: gar.application.section.premises })
    expect(within(form).getByText(/ওয়ার্ড ২৫/)).toBeInTheDocument()
    expect(
      within(form).queryByText(new RegExp(gar.application.field.ward_override_reason)),
    ).not.toBeInTheDocument()
    await user.click(within(form).getByRole('button', { name: 'pick on the map' }))
    expect(within(form).queryByText(/ওয়ার্ড ২৫/)).not.toBeInTheDocument()
    await user.click(within(form).getByRole('button', { name: gar.application.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/licence-applications/g1/form/', {
        method: 'PUT',
        body: { sections: { premises: { lat: '23.72', lon: '90.41' } } },
      }),
    )
    // two numbers "to check" told nobody that the place is outside the city
    expect(await within(form).findByRole('alert')).toHaveTextContent(gar.application.outsideCity)
  })

  it('saves one section on its own', async () => {
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/g1' },
    )
    const premises = await screen.findByRole('form', { name: gar.application.section.premises })
    await user.type(
      within(premises).getByLabelText(gar.application.field.name_bn),
      'ধানমন্ডি গ্যারেজ',
    )
    await user.click(within(premises).getByRole('button', { name: gar.application.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/licence-applications/g1/form/', {
        method: 'PUT',
        body: { sections: { premises: { name_bn: 'ধানমন্ডি গ্যারেজ' } } },
      }),
    )
  })

  it('gives the officer the applicant in full, the form and the NID check', async () => {
    as(['page.approvals', 'approval.act', 'page.applications'])
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceAppReviewPage />} />
      </Routes>,
      { route: '/licence-applications/g1' },
    )
    // the NID is shown in full on the staff screen (ADR-X01)
    expect(await screen.findByText('1987654321')).toBeInTheDocument()
    expect(screen.getByText(gar.application.field.capacity)).toBeInTheDocument()
    expect(screen.getByText(gar.application.field.trade_licence_no)).toBeInTheDocument()
    expect(screen.getByText('ওয়ার্ড ১৫')).toBeInTheDocument() // found from the pin
    expect(screen.queryByText(gar.application.field.ward_override_reason)).not.toBeInTheDocument()
    // the mock NID portal's result (the panel shows it with the time of the check)
    expect(await screen.findByText(/MATCHED/)).toBeInTheDocument()
  })
})

describe('the counter entry (X7.1)', () => {
  function counter() {
    return renderWithProviders(
      <Routes>
        <Route path="/garage/counter" element={<GarageCounterPage />} />
      </Routes>,
      { route: '/garage/counter' },
    )
  }

  it('registers the applicant and asks for the papers of the garage', async () => {
    as(['application.create_counter'])
    const user = userEvent.setup()
    counter()
    const applicant = (await screen.findByRole('heading', { name: gar.counter.applicant }))
      .parentElement as HTMLElement
    await user.type(within(applicant).getByLabelText(gar.counter.nid), '1987654321')
    await user.type(within(applicant).getByLabelText(gar.counter.nameBn), 'রুবিনা ইয়াসমিন')
    await user.type(within(applicant).getByLabelText(gar.counter.dateOfBirth), '1990-01-01')
    await user.click(screen.getByRole('button', { name: gar.counter.create }))
    // the garage's own papers (the charging station's are not asked for yet)
    expect(await screen.findByText(gar.document.nid_copy)).toBeInTheDocument()
    expect(screen.getByText(gar.document.trade_licence)).toBeInTheDocument()
    expect(screen.getByText(gar.document.fire_safety)).toBeInTheDocument()
    expect(screen.queryByText(gar.document.electricity_meter)).toBeNull()
  })

  it("sends the applicant's fields as the server reads them (B-046)", async () => {
    as(['application.create_counter'])
    const user = userEvent.setup()
    counter()
    const applicant = (await screen.findByRole('heading', { name: gar.counter.applicant }))
      .parentElement as HTMLElement
    await user.type(within(applicant).getByLabelText(gar.counter.nid), '1987654321')
    await user.type(within(applicant).getByLabelText(gar.counter.nameBn), 'রুবিনা ইয়াসমিন')
    await user.type(within(applicant).getByLabelText(gar.counter.dateOfBirth), '1990-01-01')
    await user.click(screen.getByRole('button', { name: gar.counter.create }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/garage/counter/applications/', {
        method: 'POST',
        body: expect.objectContaining({ nid: '1987654321', date_of_birth: '1990-01-01' }),
      }),
    )
  })

  it('sends the applicant to the payment panel while the fee is due', async () => {
    as(['application.create_counter'])
    const user = userEvent.setup()
    counter()
    const applicant = (await screen.findByRole('heading', { name: gar.counter.applicant }))
      .parentElement as HTMLElement
    await user.type(within(applicant).getByLabelText(gar.counter.nid), '1987654321')
    await user.type(within(applicant).getByLabelText(gar.counter.nameBn), 'রুবিনা ইয়াসমিন')
    await user.type(within(applicant).getByLabelText(gar.counter.dateOfBirth), '1990-01-01')
    await user.click(screen.getByRole('button', { name: gar.counter.create }))
    expect(await screen.findByText(gar.counter.payAtCounter)).toBeInTheDocument()
  })

  it('takes up an application that was left before the submit (G-017)', async () => {
    as(['application.create_counter'])
    const left = {
      ...COUNTER,
      applicant_name_bn: 'রুবিনা ইয়াসমিন',
      applicant_name_en: 'Rubina Yasmin',
    }
    const base = mocks.apiFetch.getMockImplementation()!
    mocks.apiFetch.mockImplementation((path: string, options?: { method?: string }) =>
      path === '/garage/counter/applications/' && !options?.method
        ? Promise.resolve([left])
        : base(path, options),
    )
    const user = userEvent.setup()
    counter()
    await user.click(await screen.findByRole('button', { name: /^(চালিয়ে যান|Continue)$/ }))
    expect(await screen.findByText(gar.counter.payAtCounter)).toBeInTheDocument()
    expect(screen.queryByText(gar.counter.feePaid)).toBeNull() // B-048: only once it is paid
    expect(screen.queryByRole('button', { name: gar.counter.create })).toBeNull()
  })

  it('names the fields the server refuses (B-047)', async () => {
    as(['application.create_counter'])
    const error = vi.spyOn(toast, 'error')
    const base = mocks.apiFetch.getMockImplementation()!
    mocks.apiFetch.mockImplementation((path: string, options?: { method?: string }) =>
      options?.method === 'POST'
        ? Promise.reject(
            new ApiError({
              status: 422,
              type: 'business_rule',
              code: 'GAR_FORM_INVALID',
              messageBn: 'ফরমের কিছু তথ্য সঠিক নয়।',
              messageEn: 'Some details are not valid.',
              data: { fields: ['safety.fire_extinguisher_count'] },
            }),
          )
        : base(path, options),
    )
    const user = userEvent.setup()
    counter()
    await user.click(await screen.findByRole('button', { name: gar.counter.create }))
    await waitFor(() =>
      expect(error).toHaveBeenCalledWith(expect.any(String), {
        description: expect.stringContaining(gar.application.field.fire_extinguisher_count),
      }),
    )
  })
})

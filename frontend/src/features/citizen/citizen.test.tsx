import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useLocation } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import HomePage from '@/apps/citizen/pages/HomePage'
import { CitizenNav } from './components/CitizenNav'
import ApplicationDetailPage from './pages/ApplicationDetailPage'
import ApplyPage from './pages/ApplyPage'
import ApplyWizardPage from './pages/ApplyWizardPage'
import ProfilePage from './pages/ProfilePage'
import VehiclesPage from './pages/VehiclesPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: { full_name_bn: 'রহিম', full_name_en: 'Rahim', email: 'r@x.com' }, isPending: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))
vi.mock('@/shared/map/BaseMap', () => ({ BaseMap: () => <div data-testid="map" /> }))
vi.mock('@/features/garages/components/PlacesLayer', () => ({ PlacesLayer: () => null }))

const PROFILE = {
  person_id: 'p1',
  name_bn: 'রহিম উদ্দিন',
  name_en: 'RAHIM UDDIN',
  father_name: 'আব্দুল',
  mother_name: 'ফাতেমা',
  date_of_birth: '1988-03-12',
  gender: 'MALE',
  mobile: '01712344521',
  email: '',
  occupation: 'ব্যবসা',
  education: 'NONE',
  marital_status: '',
  present_address: 'ঢাকা',
  permanent_address: 'কুমিল্লা',
  nid: '1987654324567',
  nid_verify_status: 'UNVERIFIED',
}
const ME = (over: Record<string, unknown> = {}) => ({
  id: 'u1',
  email: 'r@x.com',
  full_name_bn: 'রহিম',
  full_name_en: 'Rahim',
  profile_complete: true,
  link_verified: false,
  identity_locked: false,
  profile: PROFILE,
  ...over,
})
const STEP = (valid: boolean, saved = valid) => ({ saved, valid, errors: [], warnings: [] })
const NEXT_STEP = {
  code: 'WAIT_DSCC',
  title_bn: 'ডিএসসিসির অপেক্ষা',
  title_en: 'Waiting for DSCC',
  text_bn: 'আপনার কিছু করার নেই: নথি যাচাই চলছে।',
  text_en: 'Nothing to do: the documents are being checked.',
  button: null,
  due_at: null,
  amount: null,
  appointment: null,
  blocking_party: 'DSCC',
}
const APP = (over: Record<string, unknown> = {}) => ({
  id: 'a1',
  next_step: NEXT_STEP,
  application_no: 'APP-2026-000007',
  type: 'NEW',
  state: 'FORM_BOUGHT',
  basic: { name_bn: 'রহিম', name_en: 'Rahim', mobile: '01712344521', email: '' },
  form_purchase: null,
  op_zone: null,
  op_zone_code: null,
  colour_hex: null,
  owner_name_bn: '',
  owner_name_en: '',
  chassis_no: '',
  submitted_at: null,
  sla_due_on: null,
  created_at: '2026-11-21T10:00:00+06:00',
  updated_at: '2026-11-21T10:00:00+06:00',
  form_data: {},
  documents: [],
  vehicle_id: null,
  can_edit: true,
  can_withdraw: true,
  open_clarifications: [],
  return_reason: '',
  can_resubmit: false,
  form_fee: null,
  valid: false,
  steps: {
    owner: STEP(true),
    vehicle: STEP(false, false),
    zone_garage: STEP(false, false),
    drivers: STEP(false, false),
    documents: STEP(false, false),
    declaration: STEP(false, false),
  },
  ...over,
})

function routeApi(map: Record<string, unknown>) {
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    const key = `${init?.method ?? 'GET'} ${url.split('?')[0]}`
    if (key in map) {
      const v = map[key]
      return v instanceof Error ? Promise.reject(v) : Promise.resolve(v)
    }
    if (url.startsWith('/geo/lookup/wards'))
      return Promise.resolve([
        {
          id: 'w15',
          number: 15,
          name_bn: 'ওয়ার্ড ১৫',
          name_en: 'Ward 15',
          op_zone: 'z1',
          op_zone_code: 'Z1',
          colour_hex: '#1F6FD1',
        },
      ])
    if (url.startsWith('/geo/lookup/areas'))
      return Promise.resolve([
        {
          id: 'a1',
          name_bn: 'ধানমন্ডি',
          name_en: 'Dhanmondi',
          ward: 'w15',
          ward_number: 15,
          op_zone: 'z1',
          op_zone_code: 'Z1',
          colour_hex: '#1F6FD1',
        },
      ])
    if (url.startsWith('/citizen/zones')) return Promise.resolve([])
    if (url.startsWith('/citizen/garages')) return Promise.resolve([])
    if (url.startsWith('/citizen/models')) return Promise.resolve([])
    if (url.startsWith('/citizen/wards'))
      return Promise.resolve({ type: 'FeatureCollection', features: [] })
    return Promise.reject(new Error(`unexpected ${key}`))
  })
}

function Where() {
  return <p data-testid="where">{useLocation().pathname}</p>
}
function wizard(route: string) {
  return renderWithProviders(
    <>
      <Where />
      <Routes>
        <Route path="/apply/:id" element={<ApplyWizardPage />} />
        <Route path="/apply/:id/:step" element={<ApplyWizardPage />} />
        <Route path="/applications/:id" element={<p>detail page</p>} />
      </Routes>
    </>,
    { route },
  )
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('Home and navigation', () => {
  it('asks an unlinked citizen to complete the profile first', async () => {
    routeApi({
      'GET /citizen/me/': ME({ profile_complete: false, profile: null }),
      'GET /citizen/applications/': [],
    })
    renderWithProviders(<HomePage />)
    expect(await screen.findByText('প্রোফাইল সম্পূর্ণ করুন')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'নতুন আবেদন' })).toBeNull()
  })

  it('shows the new-application button and recent applications once the profile is done', async () => {
    routeApi({
      'GET /citizen/me/': ME(),
      'GET /citizen/applications/': [
        APP({ state: 'UNDER_DSCC_VERIFICATION', sla_due_on: '2026-12-31' }),
      ],
    })
    renderWithProviders(<HomePage />)
    expect(await screen.findByRole('link', { name: 'নতুন আবেদন' })).toHaveAttribute('href', '/apply')
    expect(screen.getByRole('link', { name: 'APP-2026-000007' })).toHaveAttribute(
      'href',
      '/applications/a1',
    )
    expect(screen.getByText('ডিএসসিসি যাচাই চলছে')).toBeInTheDocument()
    // X9.4: the next-step line on the card, and the to-do card (nothing waits for the citizen)
    expect(screen.getByTestId('row-next-step')).toHaveTextContent('নথি যাচাই চলছে')
    expect(await screen.findByText('আপনার জন্য কিছু অপেক্ষায় নেই।')).toBeInTheDocument()
  })

  it('lists what waits for the citizen on the to-do card, with a working button (X9.4)', async () => {
    routeApi({
      'GET /citizen/me/': ME(),
      'GET /citizen/applications/': [APP({ state: 'FITNESS_FEE_DUE' })],
      'GET /citizen/actions/': [
        {
          id: 'a1',
          application_no: 'APP-2026-000007',
          type: 'NEW',
          state: 'FITNESS_FEE_DUE',
          next_step: {
            ...NEXT_STEP,
            code: 'PAY_FEE',
            title_bn: 'ফি পরিশোধ করুন',
            text_bn: 'ফিটনেস ফি পরিশোধ করুন।',
            button: { label_bn: 'এখনই পরিশোধ করুন', label_en: 'Pay now', target: '/dues/inv1/pay' },
            amount: '500.00',
            due_at: '2026-12-20',
            blocking_party: 'CITIZEN',
          },
        },
      ],
    })
    renderWithProviders(<HomePage />)
    const card = await screen.findByTestId('todo-card')
    expect(await within(card).findByText('ফিটনেস ফি পরিশোধ করুন।')).toBeInTheDocument()
    expect(within(card).getByRole('link', { name: 'এখনই পরিশোধ করুন' })).toHaveAttribute(
      'href',
      '/dues/inv1/pay',
    )
    expect(within(card).getByTestId('next-step-due')).toHaveTextContent('২০')
  })

  it('lists an unpaid fine on the to-do card, but not a bill an application asks for (X11)', async () => {
    const bill = (id: string, kind: string, status = 'UNPAID') => ({
      id,
      kind,
      status,
      balance: '1000.00',
      due_date: '2026-12-31',
    })
    routeApi({
      'GET /citizen/me/': ME(),
      'GET /citizen/applications/': [],
      'GET /citizen/actions/': [
        {
          id: 'a1',
          application_no: 'APP-2026-000007',
          next_step: {
            ...NEXT_STEP,
            code: 'PAY_FEE',
            button: { label_bn: 'এখনই পরিশোধ করুন', label_en: 'Pay now', target: '/dues/inv1/pay' },
          },
        },
      ],
      'GET /citizen/dues/': {
        summary: { open_count: 2, open_total: '2000.00' },
        items: [bill('inv1', 'FITNESS'), bill('inv2', 'FINE'), bill('inv3', 'RENEWAL', 'PAID')],
      },
    })
    renderWithProviders(<HomePage />)
    const row = await screen.findByTestId('open-bill')
    expect(row).toHaveTextContent('জরিমানা')
    expect(within(row).getByRole('link')).toHaveAttribute('href', '/dues/inv2/pay')
    expect(screen.queryByText('আপনার জন্য কিছু অপেক্ষায় নেই।')).not.toBeInTheDocument()
  })

  it('has five large tabs, vehicles and licences together (X3.2)', () => {
    renderWithProviders(<CitizenNav />)
    const nav = screen.getByRole('navigation', { name: 'নাগরিক মেনু' })
    expect(within(nav).getAllByRole('link')).toHaveLength(5)
    expect(within(nav).getByRole('link', { name: 'ই-রিকশা ও লাইসেন্স' })).toHaveAttribute(
      'href',
      '/vehicles',
    )
    expect(within(nav).getByRole('link', { name: 'পরিশোধ ও জরিমানা' })).toHaveAttribute(
      'href',
      '/dues',
    )
  })
})

describe('Profile', () => {
  it('sets up a profile: NID first, then the form, and sends the NID in the body only', async () => {
    routeApi({
      'GET /citizen/me/': ME({ profile_complete: false, profile: null }),
      'PUT /citizen/me/profile/': PROFILE,
    })
    renderWithProviders(<ProfilePage />)
    const nid = await screen.findByLabelText('এনআইডি নম্বর')
    await userEvent.type(nid, '৯৯৯১২৩৪৫৬৭')
    await userEvent.click(screen.getByRole('button', { name: 'এগিয়ে যান' }))
    const name = await screen.findByLabelText('নাম (বাংলা)')
    expect(name).toHaveValue('রহিম') // as given at sign-up
    await userEvent.type(name, ' উদ্দিন')
    await userEvent.type(screen.getByLabelText('জন্ম তারিখ'), '1988-03-12')
    await userEvent.selectOptions(screen.getByLabelText('লিঙ্গ'), 'MALE')
    await userEvent.type(
      screen.getAllByPlaceholderText('এলাকার নাম লিখুন')[0] as HTMLElement,
      'dhan',
    )
    await userEvent.click(await screen.findByRole('option', { name: /ধানমন্ডি/ }))
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/citizen/me/profile/',
        expect.objectContaining({
          method: 'PUT',
          body: expect.objectContaining({
            nid: '9991234567',
            name_bn: 'রহিম উদ্দিন',
            present_area: 'a1',
            present_ward: 'w15',
          }),
        }),
      ),
    )
    const urls = mocks.apiFetch.mock.calls.map((c) => String(c[0]))
    expect(urls.every((u) => !u.includes('9991234567'))).toBe(true)
  })

  it('shows the neutral refusal exactly as the server words it', async () => {
    routeApi({
      'GET /citizen/me/': ME({ profile_complete: false, profile: null }),
      'PUT /citizen/me/profile/': new ApiError({
        status: 422,
        type: 'business_rule',
        code: 'PROFILE_LINK_FAILED',
        messageBn: 'যাচাই করা যায়নি — নিকটস্থ আঞ্চলিক কার্যালয়ে যোগাযোগ করুন।',
        messageEn: 'Could not verify — please contact your zonal office.',
      }),
    })
    renderWithProviders(<ProfilePage />)
    await userEvent.type(await screen.findByLabelText('এনআইডি নম্বর'), '9991234567')
    await userEvent.click(screen.getByRole('button', { name: 'এগিয়ে যান' }))
    await screen.findByLabelText('নাম (বাংলা)')
    await userEvent.type(screen.getByLabelText('জন্ম তারিখ'), '1988-03-12')
    await userEvent.selectOptions(screen.getByLabelText('লিঙ্গ'), 'MALE')
    await userEvent.type(
      screen.getAllByPlaceholderText('এলাকার নাম লিখুন')[0] as HTMLElement,
      'dhan',
    )
    await userEvent.click(await screen.findByRole('option', { name: /ধানমন্ডি/ }))
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    expect(await screen.findByText(/যাচাই করা যায়নি/)).toBeInTheDocument()
  })

  it('locks identity fields after a submission but keeps contact fields editable', async () => {
    routeApi({
      'GET /citizen/me/': ME({ identity_locked: true }),
      'PATCH /citizen/me/profile/': PROFILE,
    })
    renderWithProviders(<ProfilePage />)
    expect(await screen.findByLabelText('নাম (বাংলা)')).toBeDisabled()
    expect(screen.getByLabelText('জন্ম তারিখ')).toBeDisabled()
    expect(screen.getByLabelText('মোবাইল নম্বর')).toBeEnabled()
    expect(screen.getByText(/বদলানো যায় না/)).toBeInTheDocument()
    expect(screen.getByText('1987654324567')).toBeInTheDocument()
  })

  it('sends only what changed', async () => {
    routeApi({ 'GET /citizen/me/': ME(), 'PATCH /citizen/me/profile/': PROFILE })
    renderWithProviders(<ProfilePage />)
    const mobile = await screen.findByLabelText('মোবাইল নম্বর')
    await userEvent.clear(mobile)
    await userEvent.type(mobile, '01811111111')
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/citizen/me/profile/',
        expect.objectContaining({ method: 'PATCH', body: { mobile: '01811111111' } }),
      ),
    )
  })
})

describe('Apply', () => {
  it('needs a profile first', async () => {
    routeApi({ 'GET /citizen/me/': ME({ profile_complete: false, profile: null }) })
    renderWithProviders(<ApplyPage />)
    expect(await screen.findByText('আবেদনের আগে প্রোফাইল সম্পূর্ণ করুন।')).toBeInTheDocument()
  })

  it('explains both kinds, shows the basic details and goes to buy the form', async () => {
    routeApi({ 'GET /citizen/me/': ME(), 'POST /citizen/applications/': APP({ id: 'new1' }) })
    renderWithProviders(
      <>
        <Where />
        <Routes>
          <Route path="/" element={<ApplyPage />} />
          <Route path="/apply/:id/:step" element={<p>wizard</p>} />
        </Routes>
      </>,
    )
    await userEvent.click(await screen.findByRole('radio', { name: /নিয়মিতকরণ/ }))
    await userEvent.click(screen.getByRole('button', { name: 'ফরম কিনতে এগিয়ে যান' }))
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/apply/new1/pay'))
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      '/citizen/applications/',
      expect.objectContaining({
        body: {
          type: 'REGULARISE',
          basic: expect.objectContaining({ name_bn: 'রহিম উদ্দিন', mobile: '01712344521' }),
        },
      }),
    )
  })
})

describe('Wizard (mobile first)', () => {
  it('resumes at the first incomplete step and shows progress and a bottom action bar', async () => {
    routeApi({ 'GET /citizen/applications/a1/': APP() })
    wizard('/apply/a1')
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/apply/a1/vehicle'))
    expect(await screen.findByRole('heading', { name: 'যানবাহন', level: 2 })).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'ধাপ ১ / ৫' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' })).toBeInTheDocument()
    // a citizen can only add a new vehicle: no "find an existing one" box
    expect(screen.queryByLabelText(/চেসিস নম্বর দিয়ে খুঁজুন/)).toBeNull()
  })

  it('vehicle: a chosen vehicle shows the applicant battery panel (Form-1)', async () => {
    routeApi({
      'GET /citizen/applications/a1/': APP({
        form_data: {
          vehicle: {
            mode: 'new',
            vehicle: {},
            applicant_battery: { serial_no: 'BAT-7', capacity_ah: '100.00' },
            summary: { chassis_no: 'CH1', motor_no: 'MT1', capacity: 4 },
          },
        },
        steps: {
          owner: STEP(true),
          vehicle: STEP(true),
          zone_garage: STEP(false, false),
          drivers: STEP(false, false),
          documents: STEP(false, false),
          declaration: STEP(false, false),
        },
      }),
    })
    wizard('/apply/a1/vehicle')
    expect(await screen.findByLabelText('ব্যাটারির সিরিয়াল নম্বর')).toHaveValue('BAT-7')
    expect(screen.getByLabelText('ব্যাটারির ধারণক্ষমতা (Ah)')).toHaveValue('100.00')
  })

  it('documents: no counter receipt and no signed paper form', async () => {
    routeApi({ 'GET /citizen/applications/a1/': APP() })
    wizard('/apply/a1/documents')
    expect(await screen.findByTestId('doc-nid_copy')).toBeInTheDocument()
    expect(screen.getByTestId('doc-photo')).toBeInTheDocument()
    expect(screen.getByTestId('doc-signature')).toBeInTheDocument() // Form-1 carries the signature
    expect(screen.queryByTestId('doc-fee_receipt')).toBeNull()
    expect(screen.queryByTestId('doc-signed_form')).toBeNull()
    expect(screen.queryByLabelText('কাউন্টারের রসিদ নম্বর')).toBeNull()
  })

  it('drivers are optional and "I will drive it myself" adds the owner as a driver', async () => {
    routeApi({
      'GET /citizen/applications/a1/': APP(),
      'PUT /citizen/applications/a1/steps/drivers/': {
        step: 'drivers',
        valid: true,
        errors: [],
        warnings: [],
        application: APP(),
      },
    })
    wizard('/apply/a1/drivers')
    await userEvent.click(await screen.findByRole('checkbox', { name: 'আমি নিজেই চালাব' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/citizen/applications/a1/steps/drivers/',
        expect.objectContaining({ body: { drivers: [{ shift: 'DAY', who: 'owner' }] } }),
      ),
    )
    await userEvent.click(screen.getByRole('button', { name: 'চালক যোগ করুন' }))
    expect(await screen.findByLabelText('নাম (বাংলা)')).toBeInTheDocument()
    // X1.1: gender comes from the master list, nothing is chosen for the citizen
    const gender = screen.getByLabelText('লিঙ্গ')
    expect(gender).toHaveValue('')
    expect([...(gender as HTMLSelectElement).options].map((o) => o.textContent)).toEqual([
      '—',
      'পুরুষ',
      'নারী',
      'তৃতীয় লিঙ্গ',
    ])
  })

  it('review: confirm stays off until the declaration is ticked, then submits Form-1', async () => {
    const full = APP({
      valid: true,
      form_data: {
        vehicle: { summary: { chassis_no: 'CH1' } },
        drivers: { drivers: [] },
        documents: { items: [] },
      },
      steps: {
        owner: STEP(true),
        vehicle: STEP(true),
        zone_garage: STEP(true),
        drivers: STEP(true),
        documents: STEP(true),
        declaration: STEP(false, false),
      },
      form_fee: null,
    })
    routeApi({
      'GET /citizen/applications/a1/': full,
      'PUT /citizen/applications/a1/steps/declaration/': {
        step: 'declaration',
        valid: true,
        errors: [],
        warnings: [],
        application: { ...full, form_data: { ...full.form_data, declaration: { signed: true } } },
      },
      'POST /citizen/applications/a1/submit/': APP({ state: 'FITNESS_FEE_DUE' }),
    })
    wizard('/apply/a1/declaration')
    const confirm = await screen.findByRole('button', { name: /নিশ্চিত করে/ })
    expect(confirm).toBeDisabled()
    await userEvent.click(screen.getByRole('checkbox', { name: /আমি ঘোষণা করছি/ }))
    await waitFor(() => expect(screen.getByRole('button', { name: /নিশ্চিত করে/ })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /নিশ্চিত করে/ }))
    expect(await screen.findByText('detail page')).toBeInTheDocument()
  })

  it('buy form: shows the form fee in Bangla digits and opens Form-1 after paying', async () => {
    const due = APP({
      state: 'DRAFT',
      application_no: '',
      form_fee: { status: 'DUE', amount: '100.00', ref: null, invoice_id: 'inv1' },
    })
    routeApi({
      'GET /citizen/applications/a1/': due,
      'POST /citizen/applications/a1/mock-pay-form-fee/': APP(),
    })
    wizard('/apply/a1/pay')
    expect(await screen.findByRole('heading', { name: 'ফরম কিনুন' })).toBeInTheDocument()
    expect(screen.getByLabelText('ফরমের ফি')).toHaveTextContent('১০০')
    expect(screen.getByLabelText('নাম (ইংরেজি)')).toHaveValue('Rahim')
    expect(screen.getByRole('link', { name: 'অনলাইনে পরিশোধ' })).toHaveAttribute(
      'href',
      '/dues/inv1/pay',
    )
    await userEvent.click(screen.getByRole('button', { name: 'পরিশোধ (পরীক্ষা)' }))
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/apply/a1/vehicle'))
  })

  it('buy form: a bought form never shows the payment page again', async () => {
    routeApi({ 'GET /citizen/applications/a1/': APP() })
    wizard('/apply/a1/pay')
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/apply/a1/vehicle'))
  })

  it('a submitted application opens its detail page, not the wizard', async () => {
    routeApi({ 'GET /citizen/applications/a1/': APP({ state: 'UNDER_DSCC_VERIFICATION' }) })
    wizard('/apply/a1/vehicle')
    expect(await screen.findByText('detail page')).toBeInTheDocument()
  })

  it('an unknown application shows a not-found message', async () => {
    routeApi({
      'GET /citizen/applications/zzz/': new ApiError({
        status: 404,
        type: 'not_found',
        code: 'not_found',
        messageBn: 'নেই',
        messageEn: 'none',
      }),
    })
    wizard('/apply/zzz/vehicle')
    expect(await screen.findByText('এই আবেদন খুঁজে পাওয়া যায়নি।')).toBeInTheDocument()
  })
})

describe('Application detail', () => {
  const open = (
    app = APP({
      state: 'UNDER_DSCC_VERIFICATION',
      sla_due_on: '2026-12-31',
      form_fee: { status: 'PAID', amount: '100.00', ref: 'MOCK-1' },
    }),
  ) => {
    routeApi({
      'GET /citizen/applications/a1/': app,
      'GET /citizen/applications/a1/timeline/': [
        {
          at: '2026-11-21T10:00:00+06:00',
          event: 'CREATED',
          title_bn: 'আবেদন শুরু হয়েছে',
          title_en: 'Application started',
          by: 'you',
        },
        {
          at: '2026-11-21T10:05:00+06:00',
          event: 'SUBMITTED',
          title_bn: 'আবেদন ডিএসসিসি যাচাই চলছে',
          title_en: 'Application submitted',
          by: 'you',
          sla_due_on: '2026-12-31',
        },
        {
          at: '2026-11-22T10:05:00+06:00',
          event: 'APPROVED',
          title_bn: 'আবেদন অনুমোদিত',
          title_en: 'Application approved',
          by: 'office',
        },
      ],
      'POST /citizen/applications/a1/withdraw/': APP({ state: 'WITHDRAWN', can_withdraw: false }),
    })
    return renderWithProviders(
      <Routes>
        <Route path="/applications/:id" element={<ApplicationDetailPage />} />
      </Routes>,
      { route: '/applications/a1' },
    )
  }

  it('shows status, the decision date, the fee and a citizen-safe timeline (role only, no names)', async () => {
    open()
    expect(await screen.findByRole('heading', { name: 'APP-2026-000007' })).toBeInTheDocument()
    const status = screen.getByRole('region', { name: 'অবস্থা' })
    expect(status).toHaveTextContent('ডিএসসিসি যাচাই চলছে')
    expect(status).toHaveTextContent('৩১ ডিসেম্বর ২০২৬')
    expect(status).toHaveTextContent('পরিশোধিত')
    const items = within(await screen.findByRole('list', { name: 'অগ্রগতি' })).getAllByRole(
      'listitem',
    )
    expect(items).toHaveLength(3)
    expect(items[2]).toHaveTextContent('ডিএসসিসি কার্যালয়')
  })

  it('withdraw needs a reason and is hidden when not allowed', async () => {
    open()
    await userEvent.click(await screen.findByRole('button', { name: 'প্রত্যাহার' }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'প্রত্যাহার' })
    expect(confirm).toBeDisabled()
    await userEvent.type(within(dialog).getByRole('textbox'), 'বিক্রি করে দিয়েছি')
    await userEvent.click(confirm)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/citizen/applications/a1/withdraw/',
        expect.objectContaining({ body: { reason: 'বিক্রি করে দিয়েছি' } }),
      ),
    )
  })

  it('offers the Form-4 download only when the server says it may be downloaded', async () => {
    const { unmount } = open(
      APP({
        state: 'FITNESS_COMPLETED',
        can_withdraw: false,
        submitted_at: '2026-11-21T10:00:00Z',
      }),
    )
    await screen.findByRole('heading', { name: 'APP-2026-000007' })
    expect(screen.queryByRole('button', { name: /ফরম-৪/ })).toBeNull()
    unmount()
    open(
      APP({
        state: 'FITNESS_COMPLETED',
        can_withdraw: false,
        submitted_at: '2026-11-21T10:00:00Z',
        form4_available: true,
      }),
    )
    await screen.findByRole('heading', { name: 'APP-2026-000007' })
    expect(screen.getByRole('button', { name: /ফরম-৪/ })).toBeInTheDocument()
  })

  it('no withdraw button once review has started', async () => {
    open(APP({ state: 'UNDER_DSCC_VERIFICATION', can_withdraw: false }))
    await screen.findByRole('heading', { name: 'APP-2026-000007' })
    expect(screen.queryByRole('button', { name: 'প্রত্যাহার' })).toBeNull()
  })

  it('a bought form offers to continue Form-1; an unpaid draft offers to buy the form', async () => {
    const { unmount } = open(APP())
    expect(await screen.findByRole('link', { name: 'আবেদন চালিয়ে যান' })).toHaveAttribute(
      'href',
      '/apply/a1',
    )
    unmount()
    open(APP({ state: 'DRAFT', application_no: '' }))
    expect(await screen.findByRole('link', { name: 'ফরম কিনুন' })).toHaveAttribute(
      'href',
      '/apply/a1',
    )
  })
})

describe('My e-rickshaws', () => {
  it('shows an empty state, then the vehicles with "not registered yet"', async () => {
    routeApi({ 'GET /citizen/vehicles/': [] })
    const { unmount } = renderWithProviders(<VehiclesPage />)
    expect(await screen.findByText('এখনও কোনো ই-রিকশা নেই।')).toBeInTheDocument()
    unmount()
    routeApi({
      'GET /citizen/vehicles/': [
        {
          id: 'v1',
          chassis_no: 'CH1',
          motor_no: 'M1',
          model_name: 'S4',
          passenger_capacity: 4,
          status: 'DRAFT',
          op_zone_code: 'Z9',
          colour_hex: '#2e7d32',
          registration: null,
        },
      ],
    })
    renderWithProviders(<VehiclesPage />)
    expect(await screen.findByText('CH1')).toBeInTheDocument()
    expect(screen.getByText('এখনও নিবন্ধিত নয়।')).toBeInTheDocument()
  })
})

describe('Fitness renewal on My e-rickshaws', () => {
  const vehicle = (fitness: Record<string, unknown>) => ({
    id: 'v1',
    chassis_no: 'CH1',
    motor_no: 'M1',
    model_name: 'S4',
    passenger_capacity: 4,
    status: 'ACTIVE',
    op_zone_code: 'Z9',
    colour_hex: '#2e7d32',
    registration: {
      registration_no: 'DSCC-ER-2026-000001',
      plate_no_bn: 'ঢাকা-১',
      plate_no_en: 'DHAKA-1',
      area_code_bn: '',
      area_code_en: '',
      plate_serial: 1,
      status: 'ACTIVE',
      status_word: 'VALID',
      valid_until: '2038-11-30',
      qr_svg: '',
      has_blue_book: false,
      has_plate: false,
      has_card: false,
      fitness: {
        state: 'EXPIRING',
        valid_until: '2026-12-20',
        days_left: 10,
        legal_to_operate: true,
        renewal_application_id: null,
        renewal_application_no: null,
        ...fitness,
      },
    },
  })

  it('offers renewal inside the window, starts it and opens the new application', async () => {
    routeApi({
      'GET /citizen/vehicles/': [vehicle({})],
      'POST /citizen/vehicles/v1/fitness-renewal/': { id: 'a9', application_no: 'FIT-2026-000001' },
    })
    renderWithProviders(<VehiclesPage />)
    const block = await screen.findByTestId('fitness-block')
    expect(block).toHaveTextContent('১০ দিন')
    await userEvent.click(within(block).getByRole('button', { name: 'ফিটনেস নবায়ন করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/vehicles/v1/fitness-renewal/', {
        method: 'POST',
      }),
    )
  })

  it('says that a transfer was sent, because the application is in the buyer’s list', async () => {
    const plain = vehicle({})
    const sent = {
      ...plain,
      registration: {
        ...plain.registration,
        transfer_request: {
          application_no: 'TRF-2026-000001',
          submitted_at: '2026-12-26T01:00:00+06:00',
        },
      },
    }
    routeApi({ 'GET /citizen/vehicles/': [sent] })
    renderWithProviders(<VehiclesPage />)
    const note = await screen.findByTestId('transfer-sent')
    expect(note).toHaveTextContent('TRF-2026-000001')
    expect(note).toHaveTextContent('নতুন মালিক নিজের অ্যাকাউন্ট থেকে ফি দেবেন')
  })

  it('warns that an expired vehicle may not operate', async () => {
    routeApi({
      'GET /citizen/vehicles/': [
        vehicle({ state: 'EXPIRED', days_left: -3, legal_to_operate: false }),
      ],
    })
    renderWithProviders(<VehiclesPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent('চলাচল করতে পারবে না')
    expect(screen.getByRole('button', { name: 'ফিটনেস নবায়ন করুন' })).toBeInTheDocument()
  })

  it('shows the open renewal instead of a second button, and nothing to do while valid', async () => {
    routeApi({
      'GET /citizen/vehicles/': [
        vehicle({ renewal_application_id: 'a9', renewal_application_no: 'FIT-2026-000001' }),
      ],
    })
    const { unmount } = renderWithProviders(<VehiclesPage />)
    expect(await screen.findByRole('link', { name: /FIT-2026-000001/ })).toHaveAttribute(
      'href',
      '/applications/a9',
    )
    expect(screen.queryByRole('button', { name: 'ফিটনেস নবায়ন করুন' })).toBeNull()
    unmount()
    routeApi({
      'GET /citizen/vehicles/': [vehicle({ state: 'VALID', days_left: 200 })],
    })
    renderWithProviders(<VehiclesPage />)
    await screen.findByTestId('fitness-block')
    expect(screen.queryByRole('button', { name: 'ফিটনেস নবায়ন করুন' })).toBeNull()
  })
})

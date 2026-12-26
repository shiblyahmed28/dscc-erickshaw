import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import appeals from '@/locales/bn/appeals.json'
import gar from '@/locales/bn/garage.json'
import lic from '@/locales/bn/licences.json'
import drv from '@/locales/bn/driving.json'
import man from '@/locales/bn/manufacturer.json'
import { ApiError } from '@/shared/api/errors'
import { UiStyleContext } from '@/shared/style/context'
import { FALLBACK_APPEARANCE } from '@/shared/style/styles'
import { renderWithProviders } from '@/test/utils'
import ApplyChooserPage from './pages/ApplyChooserPage'
import LicenceApplicationPage from './pages/LicenceApplicationPage'
import LicenceAppReviewPage from './pages/LicenceAppReviewPage'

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

// the map needs a real layout engine
vi.mock('@/shared/map/LocationPicker', () => ({ LocationPicker: () => null }))

const APP = {
  id: 'a1',
  type: 'GARAGE_LICENCE',
  application_no: '',
  state: 'APP_FEE_DUE',
  state_label: { bn: 'আবেদন ফি বাকি', en: 'Application fee due' },
  next_action: { bn: 'আবেদন ফি পরিশোধ করুন; তারপর ফরম খুলবে।', en: 'Pay the fee.' },
  created_at: '2026-12-02T10:00:00+06:00',
  submitted_at: null,
  form_open: false,
  can_withdraw: true,
  sections: {},
  licence_kind: 'GARAGE',
  invoices: [
    {
      id: 'i1',
      invoice_no: 'INV-2026-000009',
      status: 'UNPAID',
      total: '500.00',
      codes: ['GAR_APP'],
    },
  ],
  required_documents: [
    { key: 'trade_licence', doc_type: 'TRADE_LICENCE', required: true, missing: true },
  ],
  documents: [],
  history: [],
  licence: null,
}

const STAFF = {
  ...APP,
  state: 'UNDER_VERIFICATION',
  state_label: { bn: 'যাচাই চলছে', en: 'Under verification' },
  application_no: 'GLA-2026-000001',
  // X7.1: the garage form's own sections (the capacity belongs to the garage part)
  sections: {
    request: { wants_garage: true, wants_charging: false },
    premises: { name_bn: 'ধানমন্ডি গ্যারেজ', lat: 23.7, lon: 90.4 },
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

/** X7.1: the garage application has its own verification screen (the mock NID portal). */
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
  form: { premises: { name_bn: 'ধানমন্ডি গ্যারেজ' }, garage: { capacity: 12 } },
  documents: [],
  nid_check: { result: 'MATCHED', matched: ['name_bn'], mismatched: [], checked_at: '2026-12-02' },
  missing_documents: [],
  flags: [],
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
    if (path.startsWith('/workflow/licence-applications/')) return Promise.resolve(STAFF)
    if (path.startsWith('/garage/verification/')) return Promise.resolve(VERIFICATION)
    if (path.startsWith('/garage/citizen/options/'))
      return Promise.resolve({ charger_types: [], ownership_bases: [] })
    if (path.includes('/payments') || path.includes('invoices')) return Promise.resolve([])
    return Promise.resolve(APP)
  })
})

describe('licence applications (X3.2)', () => {
  it('offers four cards and starts a garage licence application', async () => {
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/apply" element={<ApplyChooserPage />} />
        <Route path="/licence-applications/:id" element={<p>opened</p>} />
      </Routes>,
      { route: '/apply' },
    )
    expect(
      screen.getByRole('link', { name: lic.apps.chooser.cards.ERICKSHAW.title }),
    ).toHaveAttribute('href', '/apply/erickshaw')
    await user.click(
      screen.getByRole('button', { name: lic.apps.chooser.cards.GARAGE_LICENCE.title }),
    )
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/licence-applications/', {
        method: 'POST',
        body: { type: 'GARAGE_LICENCE' },
      }),
    )
    expect(await screen.findByText('opened')).toBeInTheDocument()
  })

  it('follows the homepage link: kind=erickshaw opens the registration, a licence kind only marks its card (H1)', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/apply" element={<ApplyChooserPage />} />
        <Route path="/apply/erickshaw" element={<p>registration page</p>} />
      </Routes>,
      { route: '/apply?kind=erickshaw' },
    )
    expect(await screen.findByText('registration page')).toBeInTheDocument()
  })

  it('marks the garage card for kind=garage and starts nothing (H1)', () => {
    mocks.apiFetch.mockClear()
    const { container } = renderWithProviders(
      <Routes>
        <Route path="/apply" element={<ApplyChooserPage />} />
      </Routes>,
      { route: '/apply?kind=garage' },
    )
    const marked = container.querySelectorAll('[data-chosen="true"]')
    expect(marked).toHaveLength(1)
    expect(
      within(marked[0] as HTMLElement).getByRole('button', {
        name: lic.apps.chooser.cards.GARAGE_LICENCE.title,
      }),
    ).toBeInTheDocument()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('opens the manufacturer card (X5.1)', () => {
    renderWithProviders(<ApplyChooserPage />)
    expect(
      screen.getByRole('button', { name: lic.apps.chooser.cards.MANUFACTURER_LICENCE.title }),
    ).toBeEnabled()
  })

  it('shows the fee screen first and no submit while the fee is due', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/a1' },
    )
    expect(await screen.findByRole('heading', { name: lic.apps.app.feeTitle })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: lic.apps.app.pay })).toHaveAttribute(
      'href',
      '/dues/i1/pay',
    )
    expect(screen.queryByRole('button', { name: lic.apps.app.submit })).toBeNull()
  })

  it('does not call a driving application approved at the learner fee (X11, I-43)', async () => {
    mocks.apiFetch.mockImplementation((path: string) =>
      Promise.resolve(
        path.includes('/payments')
          ? []
          : { ...APP, type: 'DRIVING_LICENCE', licence_kind: 'DRIVING', state: 'LICENCE_FEE_DUE' },
      ),
    )
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/a1' },
    )
    expect(await screen.findByText(lic.apps.app.drivingFeeHelp)).toBeInTheDocument()
    expect(screen.queryByText(lic.apps.app.licenceFeeHelp)).not.toBeInTheDocument()
  })

  it('holds the submit back while a manufacturer part is unsaved, and names refused fields', async () => {
    const ready = {
      ...APP,
      type: 'MANUFACTURER_LICENCE',
      state: 'FORM_OPEN',
      form_open: true,
      invoices: [],
      required_documents: [],
    }
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path.startsWith('/citizen/manufacturer-options/'))
        return Promise.resolve({ speedometers: [], seats: [2, 4], battery_types: [] })
      if (path.endsWith('/submit/'))
        return Promise.reject(
          new ApiError({
            status: 422,
            type: 'business_rule',
            code: 'MFR_FORM_INVALID',
            messageBn: 'ফরমের কিছু তথ্য সঠিক নয়।',
            messageEn: 'Some details are not valid.',
            data: { fields: ['company.bin_no'] },
          }),
        )
      return Promise.resolve(ready)
    })
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/a1' },
    )
    const submit = await screen.findByRole('button', { name: lic.apps.app.submit })
    await user.click(submit)
    expect(await screen.findByRole('alert')).toHaveTextContent(man.application.field.bin_no)
    const company = screen.getByRole('form', { name: man.application.section.company })
    await user.type(within(company).getByLabelText(man.application.field.name_en), 'P')
    expect(submit).toBeDisabled()
    expect(screen.getByText(new RegExp(man.application.saveFirst))).toBeInTheDocument()
  })

  it('names an unsaved part of the driving form in words, not by its code (B-149)', async () => {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path.startsWith('/citizen/profile')) return Promise.resolve({ name_bn: 'নাসরিন' })
      return Promise.resolve({
        ...APP,
        type: 'DRIVING_LICENCE',
        state: 'FORM_OPEN',
        form_open: true,
        invoices: [],
        required_documents: [],
        sections: {},
      })
    })
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/a1' },
    )
    const name = await screen.findByLabelText(drv.application.field.name_en)
    await user.type(name, 'N')
    const told = screen.getByText(new RegExp(man.application.saveFirst))
    expect(told).toHaveTextContent(drv.application.section.personal)
    expect(told).not.toHaveTextContent('personal')
  })

  it('lets the citizen appeal a rejected licence application (X9.1 H.4 (5))', async () => {
    // a licence application that was rejected: the appeal form must be on its page
    const rejected = {
      ...APP,
      type: 'LICENCE_RENEWAL',
      state: 'REJECTED',
      state_label: { bn: 'প্রত্যাখ্যাত', en: 'Rejected' },
      next_action: { bn: 'আপিল করুন', en: 'Appeal' },
      form_open: false,
      can_withdraw: false,
      invoices: [],
      required_documents: [],
    }
    const appealState = {
      can_appeal: true,
      deadline: '2026-12-20',
      has_rejection_letter: false,
      appeal: null,
    }
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path.includes('/appeal/')) return Promise.resolve(appealState)
      return Promise.resolve(rejected)
    })
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/a1' },
    )
    expect(await screen.findByRole('heading', { name: appeals.citizen.title })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: appeals.citizen.file })).toBeInTheDocument()
    // and it asks the server about this application, not about another one
    expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/applications/a1/appeal/')
  })

  it('gives the officer the applicant in full, the form and the task moves', async () => {
    as(['page.approvals', 'approval.act'])
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceAppReviewPage />} />
      </Routes>,
      { route: '/licence-applications/a1' },
    )
    expect(await screen.findByText('1987654321')).toBeInTheDocument()
    // X7.1: the garage application has its own form, so the officer reads the module's own
    // words (the section and the field), not the raw keys
    expect(screen.getByText(gar.application.section.premises)).toBeInTheDocument()
    expect(screen.getByText(gar.application.field.capacity)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: lic.apps.review.approve }))
    await user.click(screen.getByRole('button', { name: 'নিশ্চিত করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/approval-tasks/t1/approve/', {
        method: 'POST',
        body: { comment: '' },
      }),
    )
  })

  it('tells an officer without a task here who it waits for (B-151)', async () => {
    as(['page.applications'])
    mocks.apiFetch.mockResolvedValue({
      ...STAFF,
      task: null,
      waiting_for: [
        {
          step_bn: 'গ্যারেজ লাইসেন্স সিদ্ধান্ত',
          step_en: 'Decision',
          role_bn: 'সিআরও',
          role_en: 'CRO',
        },
      ],
    })
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceAppReviewPage />} />
      </Routes>,
      { route: '/licence-applications/a1' },
    )
    expect(
      await screen.findByText('এখন অপেক্ষা: গ্যারেজ লাইসেন্স সিদ্ধান্ত (সিআরও)'),
    ).toBeInTheDocument()
  })

  it('shows the officer the quota a larger quota is added to', async () => {
    as(['page.approvals', 'approval.act'])
    mocks.apiFetch.mockResolvedValue({
      ...STAFF,
      type: 'MODEL_APPROVAL',
      model_change: 'QUOTA_INCREASE',
      sections: { quota: { quantity: 20, reason: 'More orders' } },
      company: {
        name_bn: 'লালবাগ বাহন',
        name_en: 'Lalbagh Bahon',
        licence_no: 'DSCC-MFL-2026-00002',
        target: {
          licence_no: 'DSCC-MDL-2026-00003',
          model: { bn: 'Lalbagh L1', en: 'Lalbagh L1' },
          quota_total: 30,
          quota_used: 4,
        },
      },
    })
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceAppReviewPage />} />
      </Routes>,
      { route: '/licence-applications/a1' },
    )
    expect(await screen.findByTestId('quota-now')).toHaveTextContent('কোটা ৩০, ব্যবহৃত ৪')
    // the title names the request, not a model approval (B-106)
    expect(screen.getAllByText(new RegExp(man.apply.kind.QUOTA_INCREASE)).length).toBeGreaterThan(0)
  })

  it('tells the officer which licence a renewal is for', async () => {
    as(['page.approvals', 'approval.act'])
    mocks.apiFetch.mockResolvedValue({
      ...STAFF,
      type: 'LICENCE_RENEWAL',
      sections: {},
      licence: {
        id: 'l1',
        licence_no: 'DSCC-GRL-2026-00005',
        status: 'ACTIVE',
        kind: 'GARAGE',
        valid_until: '2027-01-08',
        subject: { bn: 'আল-আমিন গ্যারেজ', en: 'Al-Amin Garage' },
      },
    })
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceAppReviewPage />} />
      </Routes>,
      { route: '/licence-applications/a1' },
    )
    const line = await screen.findByTestId('renewed-licence')
    expect(line).toHaveTextContent('DSCC-GRL-2026-00005')
    expect(line).toHaveTextContent('আল-আমিন গ্যারেজ')
    expect(line).toHaveTextContent('৮ জানুয়ারি ২০২৭')
  })

  it('in nothi: the same review as a file, with the moves in the decision box (X12.4)', async () => {
    as(['page.approvals', 'approval.act'])
    const user = userEvent.setup()
    const value = {
      style: 'nothi' as const,
      appearance: FALLBACK_APPEARANCE,
      choice: 'nothi' as const,
      choose: () => {},
      adopt: () => {},
    }
    renderWithProviders(
      <UiStyleContext.Provider value={value}>
        <Routes>
          <Route path="/licence-applications/:id" element={<LicenceAppReviewPage />} />
        </Routes>
      </UiStyleContext.Provider>,
      { route: '/licence-applications/a1' },
    )
    expect(await screen.findByText('1987654321')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'ফাইল' })).toHaveAttribute('aria-selected', 'true')
    const box = screen.getByRole('region', { name: 'সিদ্ধান্ত' })
    await user.click(within(box).getByRole('button', { name: lic.apps.review.approve }))
    await user.click(screen.getByRole('button', { name: 'নিশ্চিত করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/approval-tasks/t1/approve/', {
        method: 'POST',
        body: { comment: '' },
      }),
    )
  })
})

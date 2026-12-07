import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import drv from '@/locales/bn/driving.json'
import lic from '@/locales/bn/licences.json'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import LicenceApplicationPage from '@/features/licenceApps/pages/LicenceApplicationPage'
import LicenceAppReviewPage from '@/features/licenceApps/pages/LicenceAppReviewPage'
import DrivingCounterPage from './pages/DrivingCounterPage'
import { WAITING_TRACKER } from '@/test/tracker'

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
  blood_groups: ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
  required_documents: ['nid_copy', 'photo', 'medical_certificate'],
  optional_documents: [],
  minimum_age: 18,
  sections: ['personal', 'address'],
}

const DRIVING = {
  id: 'd1',
  type: 'DRIVING_LICENCE',
  application_no: 'DLA-2026-000001',
  state: 'FORM_OPEN',
  state_label: { bn: 'ফরম খোলা', en: 'Form open' },
  next_action: { bn: 'ফরম পূরণ করুন।', en: 'Fill the form.' },
  created_at: '2026-12-04T10:00:00+06:00',
  submitted_at: null,
  form_open: true,
  can_withdraw: true,
  sections: {},
  licence_kind: 'LEARNER',
  invoices: [],
  required_documents: [],
  documents: [],
  history: [],
  licence: null,
}

const STAFF = {
  ...DRIVING,
  state: 'UNDER_VERIFICATION',
  form_open: false,
  sections: {
    personal: { name_bn: 'মাহমুদা আক্তার', blood_group: 'B+' },
    address: { district: 'ঢাকা' },
  },
  applicant: {
    id: 'p1',
    name_bn: 'মাহমুদা আক্তার',
    name_en: 'MAHMUDA AKTER',
    nid: '1987654321',
    mobile: '01711223344',
    email: '',
    address: 'বাড়ি ১২, রোড ৩',
  },
  task: { id: 't1', step_bn: 'তথ্য ও নথি যাচাই', step_en: 'Verification', allow_reject: true },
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
    if (path.startsWith('/driving/citizen/options/')) return Promise.resolve(OPTIONS)
    if (path.startsWith('/driving/options/')) return Promise.resolve(OPTIONS)
    if (path.startsWith('/workflow/licence-applications/')) return Promise.resolve(STAFF)
    if (path.startsWith('/driving/verification/'))
      return Promise.resolve({
        applicant: {},
        form: {},
        documents: [],
        nid_check: { result: 'MATCHED', matched: ['name'], mismatched: [], checked_at: '' },
        missing_documents: [],
        flags: [],
      })
    if (path.includes('/payments') || path.includes('invoices')) return Promise.resolve([])
    return Promise.resolve(DRIVING)
  })
})

describe('the driving licence application (X6.1)', () => {
  it('shows the applicant the personal and the address sections', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/d1' },
    )
    expect(
      await screen.findByRole('form', { name: drv.application.section.personal }),
    ).toBeInTheDocument()
    expect(screen.getByRole('form', { name: drv.application.section.address })).toBeInTheDocument()
    // the blood groups come from the server's options
    expect(await screen.findByLabelText(drv.application.field.blood_group)).toBeInTheDocument()
  })

  it('saves one section on its own and tells the applicant it is saved', async () => {
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/d1' },
    )
    const personal = await screen.findByRole('form', { name: drv.application.section.personal })
    await user.type(within(personal).getByLabelText(drv.application.field.name_bn), 'মাহমুদা আক্তার')
    await user.click(within(personal).getByRole('button', { name: drv.application.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/licence-applications/d1/form/', {
        method: 'PUT',
        body: { sections: { personal: { name_bn: 'মাহমুদা আক্তার' } } },
      }),
    )
  })

  it('names the fields the server refused (a DL_ refusal)', async () => {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path.endsWith('/tracker/')) return Promise.resolve(WAITING_TRACKER)
      if (path.startsWith('/driving/citizen/options/')) return Promise.resolve(OPTIONS)
      if (path.endsWith('/submit/'))
        return Promise.reject(
          new ApiError({
            status: 422,
            type: 'business_rule',
            code: 'DL_FORM_INVALID',
            messageBn: 'ফরমের কিছু তথ্য সঠিক নয়।',
            messageEn: 'Some details are not valid.',
            data: { fields: ['personal.blood_group'] },
          }),
        )
      return Promise.resolve(DRIVING)
    })
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceApplicationPage />} />
      </Routes>,
      { route: '/licence-applications/d1' },
    )
    await user.click(await screen.findByRole('button', { name: lic.apps.app.submit }))
    expect(await screen.findByRole('alert')).toHaveTextContent(drv.application.field.blood_group)
  })

  it('gives the officer the applicant in full, the form and the NID check', async () => {
    as(['page.approvals', 'approval.act', 'page.applications'])
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceAppReviewPage />} />
      </Routes>,
      { route: '/licence-applications/d1' },
    )
    // the NID is shown in full on the staff screen (ADR-X01)
    expect(await screen.findByText('1987654321')).toBeInTheDocument()
    expect(screen.getByText(drv.application.field.district)).toBeInTheDocument()
    expect(screen.getByText(drv.application.field.blood_group)).toBeInTheDocument()
    // the mock NID portal's result
    expect(await screen.findByText('MATCHED')).toBeInTheDocument()
  })
})

describe('the counter entry (X6.1)', () => {
  function counter() {
    return renderWithProviders(
      <Routes>
        <Route path="/driving/counter" element={<DrivingCounterPage />} />
      </Routes>,
      { route: '/driving/counter' },
    )
  }

  it('asks for the blood group once, in the form', async () => {
    as(['application.create_counter'])
    counter()
    // the form's personal section carries the blood group, as a choice of the server's list
    const blood = await screen.findByLabelText(drv.application.field.blood_group)
    expect(blood.tagName).toBe('SELECT')
    expect(screen.getAllByLabelText(drv.application.field.blood_group)).toHaveLength(1)
    expect(
      await within(blood as HTMLSelectElement).findByRole('option', { name: 'B+' }),
    ).toBeInTheDocument()
  })

  it('names the papers it asks for', async () => {
    as(['application.create_counter'])
    const user = userEvent.setup()
    counter()
    // the papers are listed once the application is registered
    const applicant = (await screen.findByRole('heading', { name: drv.counter.applicant }))
      .parentElement as HTMLElement
    await user.type(within(applicant).getByLabelText(drv.counter.nid), '1987654321')
    await user.type(within(applicant).getByLabelText(drv.counter.nameBn), 'মাহমুদা আক্তার')
    await user.type(within(applicant).getByLabelText(drv.counter.dateOfBirth), '1990-04-01')
    await user.click(screen.getByRole('button', { name: drv.counter.create }))
    expect(await screen.findByText(drv.document.nid_copy)).toBeInTheDocument()
    expect(screen.getByText(drv.document.photo)).toBeInTheDocument()
    expect(screen.getByText(drv.document.medical_certificate)).toBeInTheDocument()
  })
})

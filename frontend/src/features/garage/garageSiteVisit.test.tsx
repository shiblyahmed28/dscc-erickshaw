import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import LicenceAppReviewPage from '@/features/licenceApps/pages/LicenceAppReviewPage'
import gar from '@/locales/bn/garage.json'
import lics from '@/locales/bn/licences.json'
import { renderWithProviders } from '@/test/utils'
import GarageSiteVisitPage from './pages/GarageSiteVisitPage'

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

/** The inspector's list: one garage application and one that asks for both. */
const ROWS = {
  rows: [
    {
      id: 'g1',
      application_no: 'GLA-2026-000001',
      state: 'SITE_VISIT',
      applicant_name: 'রুবিনা ইয়াসমিন',
      wants_garage: true,
      wants_charging: false,
      checklist_kinds: ['GARAGE_SITE'],
    },
    {
      id: 'g2',
      application_no: 'GLA-2026-000002',
      state: 'SITE_VISIT',
      applicant_name: 'কামাল উদ্দিন',
      wants_garage: true,
      wants_charging: true,
      checklist_kinds: ['GARAGE_SITE', 'CHARGING_SITE'],
    },
  ],
}

/** The review payload with the gates of the CRO's decision that do not hold yet (X7.2). */
const REVIEW = {
  id: 'g1',
  type: 'GARAGE_LICENCE',
  application_no: 'GLA-2026-000001',
  state: 'SITE_VISIT',
  state_label: { bn: 'সাইট ভিজিট', en: 'Site visit' },
  next_action: { bn: '', en: '' },
  created_at: '2026-12-04T10:00:00+06:00',
  submitted_at: '2026-12-04T11:00:00+06:00',
  form_open: false,
  can_withdraw: false,
  sections: { request: { wants_garage: true } },
  licence_kind: 'GARAGE',
  invoices: [],
  required_documents: [],
  documents: [],
  history: [],
  licence: null,
  applicant: {
    id: 'p1',
    name_bn: 'রুবিনা ইয়াসমিন',
    name_en: 'RUBINA YASMIN',
    nid: '1987654321',
    mobile: '01911002233',
    email: '',
    address: 'ধানমন্ডি',
  },
  task: {
    id: 't1',
    step_bn: 'সাইট ভিজিট',
    step_en: 'Site visit',
    allow_reject: false,
    gate_failures: [
      {
        gate: 'VISIT_DONE',
        message_bn: 'সাইট ভিজিট এখনও হয়নি।',
        message_en: 'The site visit has not happened yet.',
      },
      {
        gate: 'CHECKLISTS_PASSED',
        message_bn: 'চেকলিস্ট পাস করেনি।',
        message_en: 'The checklists have not passed.',
      },
    ],
  },
}

/** What the verification officer reads (the panel the review page carries). */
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

function as(permissions: string[]) {
  mocks.me = {
    data: { id: 'u', permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path.startsWith('/garage/site-visit/applications/')) return Promise.resolve(ROWS)
    if (path.startsWith('/garage/verification/')) return Promise.resolve(VERIFICATION)
    if (path.startsWith('/workflow/licence-applications/')) return Promise.resolve(REVIEW)
    if (path.startsWith('/licensing/')) return Promise.resolve([])
    return Promise.resolve([])
  })
})

describe("the garage inspector's screen (X7.2)", () => {
  function page() {
    return renderWithProviders(
      <Routes>
        <Route path="/garage/site-visit" element={<GarageSiteVisitPage />} />
      </Routes>,
      { route: '/garage/site-visit' },
    )
  }

  it('lists the applications that wait for the site visit', async () => {
    as(['page.applications'])
    page()
    expect(await screen.findByText(/GLA-2026-000001/)).toBeInTheDocument()
    expect(screen.getByText(/GLA-2026-000002/)).toBeInTheDocument()
    expect(screen.getByText(/রুবিনা ইয়াসমিন/)).toBeInTheDocument()
    expect(screen.getByText(/কামাল উদ্দিন/)).toBeInTheDocument()
  })

  it('says what each application asks for', async () => {
    as(['page.applications'])
    page()
    await screen.findByText(/GLA-2026-000001/)
    // the first application asks for the garage only
    expect(screen.getAllByText(gar.siteVisit.garage)).toHaveLength(2)
    // the second asks for the garage and the charging point
    expect(screen.getAllByText(gar.siteVisit.charging)).toHaveLength(1)
  })

  it('opens the visit, where the appointment and the site checklists are', async () => {
    as(['page.applications', 'page.appointments', 'page.checklists'])
    const user = userEvent.setup()
    page()
    const open = await screen.findAllByRole('button', { name: gar.siteVisit.open })
    await user.click(open[0]!)
    // the appointment panel (X3.3) and the checklist panel (X3.3) are both there
    expect(await screen.findByText('অ্যাপয়েন্টমেন্ট')).toBeInTheDocument()
    expect(screen.getByText('চেকলিস্ট')).toBeInTheDocument()
  })
})

describe("the CRO's decision (X7.2)", () => {
  it('shows why the approval is closed while a gate does not hold', async () => {
    as(['page.applications', 'approval.act'])
    renderWithProviders(
      <Routes>
        <Route path="/licence-applications/:id" element={<LicenceAppReviewPage />} />
      </Routes>,
      { route: '/licence-applications/g1' },
    )
    expect(await screen.findByText(lics.apps.review.gates)).toBeInTheDocument()
    expect(screen.getByText('সাইট ভিজিট এখনও হয়নি।')).toBeInTheDocument()
    expect(screen.getByText('চেকলিস্ট পাস করেনি।')).toBeInTheDocument()
    // the approval is closed while a gate holds
    await waitFor(() =>
      expect(screen.getByRole('button', { name: lics.apps.review.approve })).toBeDisabled(),
    )
  })
})

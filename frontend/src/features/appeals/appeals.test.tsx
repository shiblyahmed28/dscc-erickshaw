import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/appeals.json'
import { renderWithProviders } from '@/test/utils'
import { RequestDialog } from '@/features/registration/components/RequestDialog'
import { CitizenAppeal } from './components/CitizenAppeal'
import { RejectionActions } from './components/RejectionActions'
import { daysLeft } from './lib/days'
import AppealDecisionPage from './pages/AppealDecisionPage'
import AppealsPage from './pages/AppealsPage'
import type { Appeal } from './types'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
}

const appeal = (over: Partial<Appeal> = {}): Appeal => ({
  id: 'p1',
  appeal_no: 'APL-2026-000001',
  application_id: 'a1',
  application_no: 'APP-2026-000042',
  application_type: 'NEW',
  owner_name: { bn: 'রহিম', en: 'Rahim' },
  reason_bn: 'নথি অসম্পূর্ণ',
  reason_en: 'Documents incomplete',
  grounds: 'The documents were complete.',
  file_ids: [],
  filed_on: '2026-11-21',
  deadline_on: '2026-12-06',
  appeal_deadline: '2026-12-06',
  rejected_by_name: { bn: 'অনুমোদনকারী', en: 'Approver' },
  decision: '',
  decision_note: '',
  decided_by_name: null,
  decided_at: null,
  can_decide: true,
  has_letter: false,
  created_at: '2026-11-21T10:00:00+06:00',
  ...over,
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['appeal.decide'])
})

describe('daysLeft', () => {
  it('counts calendar days to the deadline, inclusive of today', () => {
    const today = new Date(2026, 10, 21)
    expect(daysLeft('2026-11-21', today)).toBe(0)
    expect(daysLeft('2026-12-06', today)).toBe(15)
    expect(daysLeft('2026-11-20', today)).toBe(-1)
  })
})

describe('Citizen appeal', () => {
  it('a rejected application shows the deadline and files the appeal with the grounds', async () => {
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) => {
      if (init?.method === 'POST')
        return Promise.resolve({
          can_appeal: false,
          deadline: '2999-01-01',
          has_rejection_letter: true,
          appeal: {
            appeal_no: 'APL-1',
            filed_on: '2026-11-21',
            decision: '',
            decision_note: '',
            has_letter: false,
          },
        })
      return Promise.resolve({
        can_appeal: true,
        deadline: '2999-01-01',
        has_rejection_letter: true,
        reason_bn: 'এনআইডি মেলেনি।',
        reason_en: 'The NID does not match.',
        appeal: null,
      })
    })
    const user = userEvent.setup()
    renderWithProviders(<CitizenAppeal applicationId="a1" />)
    expect(
      await screen.findByRole('button', { name: 'প্রত্যাখ্যানের নোটিশ ডাউনলোড' }),
    ).toBeInTheDocument()
    expect(screen.getByText(/আপনি .* পর্যন্ত আপিল করতে পারবেন/)).toBeInTheDocument()
    expect(screen.getByText('এনআইডি মেলেনি।', { exact: false })).toBeInTheDocument()
    const file = screen.getByRole('button', { name: 'আপিল করুন' })
    expect(file).toBeDisabled()
    await user.type(screen.getByLabelText('সিদ্ধান্তের সাথে আপনি কেন একমত নন?'), 'নথি সম্পূর্ণ ছিল')
    await user.click(file)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/applications/a1/appeal/', {
        method: 'POST',
        body: { grounds: 'নথি সম্পূর্ণ ছিল', file_ids: [] },
      }),
    )
  })

  it('after the window or after an appeal there is no form; the outcome is shown', async () => {
    mocks.apiFetch.mockResolvedValue({
      can_appeal: false,
      deadline: '2026-12-06',
      has_rejection_letter: false,
      appeal: {
        appeal_no: 'APL-2026-000001',
        filed_on: '2026-11-21',
        decision: 'UPHELD',
        decision_note: 'Rejection stands.',
        has_letter: true,
      },
    })
    renderWithProviders(<CitizenAppeal applicationId="a1" />)
    expect(await screen.findByText('প্রত্যাখ্যান বহাল (চূড়ান্ত)')).toBeInTheDocument()
    expect(screen.getByText('Rejection stands.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'আপিলের সিদ্ধান্ত ডাউনলোড' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'আপিল করুন' })).not.toBeInTheDocument()
  })
})

describe('Appeals inbox and decision', () => {
  it('lists waiting appeals with the application and applicant', async () => {
    mocks.apiFetch.mockResolvedValue({ count: 1, results: [appeal()] })
    renderWithProviders(<AppealsPage />)
    expect(await screen.findByRole('link', { name: 'APL-2026-000001' })).toHaveAttribute(
      'href',
      '/appeals/p1',
    )
    expect(screen.getByText('APP-2026-000042')).toBeInTheDocument()
    expect(mocks.apiFetch.mock.calls[0]?.[0]).toContain('status=pending')
  })

  function open(a: Appeal) {
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
      Promise.resolve(init?.method === 'POST' ? { ...a, decision: 'OVERTURNED' } : a),
    )
    return renderWithProviders(
      <Routes>
        <Route path="/appeals/:id" element={<AppealDecisionPage />} />
      </Routes>,
      { route: '/appeals/p1' },
    )
  }

  it('a senior user needs a reason and then decides', async () => {
    const user = userEvent.setup()
    open(appeal())
    const overturn = await screen.findByRole('button', { name: 'প্রত্যাখ্যান বাতিল করুন' })
    expect(overturn).toBeDisabled()
    await user.type(screen.getByLabelText('সিদ্ধান্তের কারণ'), 'নথি সম্পূর্ণ')
    await user.click(overturn)
    // final either way: nothing is sent before the officer has confirmed it (B-146)
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText(bn.confirm.OVERTURNED)).toBeInTheDocument()
    expect(mocks.apiFetch).not.toHaveBeenCalledWith(
      '/workflow/appeals/p1/decide/',
      expect.anything(),
    )
    await user.click(within(dialog).getByRole('button', { name: 'প্রত্যাখ্যান বাতিল করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/appeals/p1/decide/', {
        method: 'POST',
        body: { decision: 'OVERTURNED', note: 'নথি সম্পূর্ণ' },
      }),
    )
  })

  it('opens the application that is judged, for a reader of applications', async () => {
    as(['appeal.decide', 'application.view'])
    open(appeal())
    expect(await screen.findByRole('link', { name: 'APP-2026-000042' })).toHaveAttribute(
      'href',
      '/applications/a1',
    )
  })

  it('opens the papers the applicant sent with the appeal', async () => {
    const user = userEvent.setup()
    open(appeal({ file_ids: ['f1', 'f2'] }))
    await user.click(await screen.findByRole('button', { name: 'সংযুক্ত নথি ২' }))
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledWith('/core/files/f2/url/?inline=1'))
  })

  it('someone who is not senior to the rejecter sees why they cannot decide', async () => {
    open(appeal({ can_decide: false }))
    expect(await screen.findByText(/উচ্চতর কর্মকর্তা/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'প্রত্যাখ্যান বাতিল করুন' })).not.toBeInTheDocument()
  })

  it('a decided appeal shows the outcome, the note and the letter', async () => {
    open(
      appeal({
        decision: 'UPHELD',
        decision_note: 'Final.',
        decided_at: '2026-11-22T10:00:00+06:00',
        decided_by_name: { bn: 'অ্যাডমিন', en: 'Admin' },
        has_letter: true,
      }),
    )
    expect(await screen.findByText('প্রত্যাখ্যান বহাল')).toBeInTheDocument()
    expect(screen.getByText('Final.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'সিদ্ধান্তের চিঠির পিডিএফ' })).toBeInTheDocument()
  })
})

describe('Officer: rejected application', () => {
  it('offers no second appeal after one, and none after the last day (B-147)', () => {
    as(['application.create_counter', 'appeal.decide'])
    const first = renderWithProviders(
      <RejectionActions
        application={{
          id: 'a1',
          state: 'REJECTED',
          appeal_deadline: '2099-12-06',
          appeal: { id: 'p1', appeal_no: 'APL-2026-000001', decision: 'UPHELD' },
        }}
      />,
    )
    expect(screen.getByRole('link', { name: 'APL-2026-000001' })).toBeInTheDocument()
    expect(screen.getByText('প্রত্যাখ্যান বহাল')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'আপিল দাখিল করুন' })).not.toBeInTheDocument()
    first.unmount()
    renderWithProviders(
      <RejectionActions
        application={{ id: 'a1', state: 'REJECTED', appeal_deadline: '2020-12-06' }}
      />,
    )
    expect(screen.getByText(/তারিখে শেষ হয়েছে/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'আপিল দাখিল করুন' })).not.toBeInTheDocument()
  })

  it('offers the letter, and filing an appeal only to counter staff while it is rejected', () => {
    as(['application.create_counter'])
    const { unmount } = renderWithProviders(
      <RejectionActions
        application={{ id: 'a1', state: 'REJECTED', appeal_deadline: '2099-12-06' }}
      />,
    )
    expect(screen.getByRole('button', { name: 'প্রত্যাখ্যানের নোটিশের পিডিএফ' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'আপিল দাখিল করুন' })).toBeInTheDocument()
    unmount()
    const appealed = renderWithProviders(
      <RejectionActions application={{ id: 'a1', state: 'APPEALED' }} />,
    )
    expect(screen.queryByRole('button', { name: 'আপিল দাখিল করুন' })).not.toBeInTheDocument()
    appealed.unmount()
    const other = renderWithProviders(
      <RejectionActions application={{ id: 'a1', state: 'UNDER_DSCC_VERIFICATION' }} />,
    )
    expect(other.container).toBeEmptyDOMElement()
  })
})

describe('Request dialog', () => {
  it('a cancellation needs a reason and posts it', async () => {
    mocks.apiFetch.mockResolvedValue({ application_no: 'APP-1' })
    const user = userEvent.setup()
    renderWithProviders(
      <RequestDialog
        kind="CANCEL"
        endpoint="/fleet/registrations/r1/requests/"
        onClose={() => {}}
      />,
    )
    const send = screen.getByRole('button', { name: 'অনুরোধ জমা দিন' })
    expect(send).toBeDisabled()
    await user.type(screen.getByLabelText('কারণ'), 'যান বাতিল')
    await user.click(send)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/requests/', {
        method: 'POST',
        body: { type: 'CANCEL', reason: 'যান বাতিল' },
      }),
    )
  })

  it('a duplicate sends LOST by default with the GD number; a transfer waits for NID and consent', async () => {
    mocks.apiFetch.mockResolvedValue({ application_no: 'APP-2' })
    const user = userEvent.setup()
    const dup = renderWithProviders(
      <RequestDialog
        kind="DUPLICATE_PLATE"
        endpoint="/citizen/vehicles/v1/requests/"
        citizen
        onClose={() => {}}
      />,
    )
    // a lost plate cannot be asked for without the police GD number (ADR-X92)
    expect(screen.getByRole('button', { name: 'অনুরোধ জমা দিন' })).toBeDisabled()
    await user.type(screen.getByLabelText(/থানার জিডি নম্বর/), 'GD-12')
    await user.click(screen.getByRole('button', { name: 'অনুরোধ জমা দিন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/vehicles/v1/requests/', {
        method: 'POST',
        body: { type: 'DUPLICATE_PLATE', reason: 'LOST', gd_number: 'GD-12' },
      }),
    )
    dup.unmount()
    renderWithProviders(
      <RequestDialog
        kind="TRANSFER"
        endpoint="/citizen/vehicles/v1/requests/"
        citizen
        onClose={() => {}}
      />,
    )
    expect(screen.getByRole('button', { name: 'অনুরোধ জমা দিন' })).toBeDisabled()
    expect(screen.queryByLabelText(/ব্যক্তি আইডি/)).not.toBeInTheDocument() // a citizen names the buyer by NID only
  })
})

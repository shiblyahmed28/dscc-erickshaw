import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bnApprovals from '@/locales/bn/approvals.json'
import { renderWithProviders } from '@/test/utils'
import { DecisionPanel } from './components/DecisionPanel'
import { SlaChip } from './components/SlaChip'
import applicationWords from '@/locales/bn/applications.json'
import InboxPage from './pages/InboxPage'
import PolicyEditorPage from './pages/PolicyEditorPage'
import TaskReviewPage from './pages/TaskReviewPage'
import { ApiError } from '@/shared/api/errors'
import type { ApprovalTask, ApprovalTaskDetail, Policy, TaskLimits } from './types'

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

const task = (over: Partial<ApprovalTask> = {}): ApprovalTask => ({
  id: 't1',
  application: {
    id: 'a1',
    application_no: 'APP-2026-000042',
    type: 'NEW',
    state: 'UNDER_DSCC_VERIFICATION',
    channel: 'COUNTER',
    flags: [],
    op_zone_code: 'Z3',
    colour_hex: '#2e7d32',
    owner_name_bn: 'রহিম উদ্দিন',
    owner_name_en: 'RAHIM UDDIN',
    chassis_no: 'CH1',
    sla_due_on: '2026-12-31',
  },
  step: {
    step_no: 1,
    name_bn: 'নথি যাচাই',
    name_en: 'Document check',
    role_code: 'reviewer',
    role_name_bn: 'পর্যালোচক',
    role_name_en: 'Reviewer',
    mode: 'ANY_ONE',
    gates: ['DOCS_VERIFIED'],
    is_final: false,
    allow_reject: false,
  },
  status: 'PENDING',
  assignee_user: null,
  claimed_by: null,
  claimed_until: null,
  claimed_by_me: false,
  due_on: '2026-12-08',
  sla_state: 'GREEN',
  paused: false,
  can_act: true,
  decided_at: null,
  comment: '',
  created_at: '2026-12-01T10:00:00+06:00',
  ...over,
})
const detail = (over: Partial<ApprovalTaskDetail> = {}): ApprovalTaskDetail => ({
  ...task(),
  gate_failures: [],
  open_clarification: null,
  escalations: [],
  chassis_review: null,
  reject_min_chars: 20,
  can_escalate: false,
  can_reassign: false,
  fitness: null,
  limits: null,
  ...over,
})

function routeApi(map: Record<string, unknown>) {
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    const key = `${init?.method ?? 'GET'} ${url.split('?')[0]}`
    if (key in map) return Promise.resolve(map[key])
    return Promise.reject(new Error(`unexpected ${key}`))
  })
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['page.approvals', 'approval.act'])
})

describe('Decision panel: per-NID limit warning', () => {
  const limits = (over: Partial<NonNullable<TaskLimits['nid']>> = {}): TaskLimits => ({
    nid: {
      count: 5,
      limit: 5,
      mode: 'WARN' as const,
      exceeds: true,
      breakdown: { registered: 5, approved: 0, open: 0, declared: 0, other_cc: 0 },
      cities: {},
      hub_ok: true,
      hub_warning: false,
      ack_required: true,
      ...over,
    },
    quota: null,
    acknowledged: false,
  })

  it('lists the registrations in other city corporations (X2.6)', async () => {
    const user = userEvent.setup()
    const nid = limits({
      count: 5,
      breakdown: { registered: 3, approved: 0, open: 0, declared: 0, other_cc: 2 },
      cities: { DNCC: 2 },
    })
    renderWithProviders(<DecisionPanel task={detail({ claimed_by_me: true, limits: nid })} />)
    await user.click(screen.getByRole('button', { name: /^অনুমোদন$/ }))
    expect(screen.getByRole('status')).toHaveTextContent('অন্য সিটি কর্পোরেশনে নিবন্ধন')
    expect(screen.getByRole('status')).toHaveTextContent('DNCC: ২')
  })

  it('warns when the national hub could not be reached (X2.6)', async () => {
    const user = userEvent.setup()
    const nid = limits({ exceeds: false, ack_required: false, hub_ok: false, hub_warning: true })
    renderWithProviders(<DecisionPanel task={detail({ claimed_by_me: true, limits: nid })} />)
    await user.click(screen.getByRole('button', { name: /^অনুমোদন$/ }))
    expect(screen.getByRole('status')).toHaveTextContent('জাতীয় এনআইডি হাবে যোগাযোগ করা যায়নি')
  })

  it('shows the count and breakdown and keeps Confirm off until it is acknowledged with a comment', async () => {
    as(['page.approvals', 'approval.act'])
    mocks.apiFetch.mockResolvedValue({})
    const user = userEvent.setup()
    renderWithProviders(<DecisionPanel task={detail({ claimed_by_me: true, limits: limits() })} />)
    await user.click(screen.getByRole('button', { name: /^অনুমোদন$/ }))
    expect(screen.getByRole('status')).toHaveTextContent('৫টির মধ্যে ৫টি')
    expect(screen.getByRole('status')).toHaveTextContent('নিবন্ধিত: ৫')
    const confirm = screen.getByRole('button', { name: 'নিশ্চিত করুন' })
    expect(confirm).toBeDisabled()
    await user.type(screen.getByLabelText('মন্তব্য (ঐচ্ছিক)'), 'পর্যালোচনা করেছি')
    expect(confirm).toBeDisabled() // a comment alone is not enough
    await user.click(screen.getByLabelText('আমি এনআইডি সীমার সতর্কতা পর্যালোচনা করেছি'))
    expect(confirm).toBeEnabled()
    await user.click(confirm)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/workflow/approval-tasks/t1/approve/',
        expect.objectContaining({
          body: { comment: 'পর্যালোচনা করেছি', limit_acknowledged: true },
        }),
      ),
    )
  })

  it('asks for nothing extra when the owner is within the limit', async () => {
    as(['page.approvals', 'approval.act'])
    const user = userEvent.setup()
    renderWithProviders(
      <DecisionPanel
        task={detail({
          claimed_by_me: true,
          limits: limits({ exceeds: false, ack_required: false }),
        })}
      />,
    )
    await user.click(screen.getByRole('button', { name: /^অনুমোদন$/ }))
    expect(
      screen.queryByLabelText('আমি এনআইডি সীমার সতর্কতা পর্যালোচনা করেছি'),
    ).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'নিশ্চিত করুন' })).toBeEnabled()
  })
})

describe('SlaChip', () => {
  it.each([
    ['GREEN', 'সময়মতো'],
    ['AMBER', 'সময় ঘনিয়ে এসেছে'],
    ['RED', 'সময় পেরিয়েছে'],
  ] as const)('%s is written in words', (state, text) => {
    renderWithProviders(<SlaChip state={state} dueOn="2026-12-08" />)
    expect(screen.getByText(text)).toBeInTheDocument()
    expect(screen.getByText('৮ ডিসেম্বর ২০২৬')).toBeInTheDocument()
  })

  it('a paused task says it is waiting for the applicant', () => {
    renderWithProviders(<SlaChip state="GREEN" dueOn={null} paused />)
    expect(screen.getByText(/স্থগিত/)).toBeInTheDocument()
  })
})

describe('Inbox', () => {
  const page = (rows: ApprovalTask[]) => ({
    count: rows.length,
    next: null,
    previous: null,
    results: rows,
  })

  it('lists my tasks with the deadline state, and asks the API for the chosen tab and filters', async () => {
    routeApi({
      'GET /workflow/approval-tasks/': page([
        task({ sla_state: 'RED' }),
        task({ id: 't2', sla_state: 'AMBER' }),
      ]),
      'GET /workflow/approval-tasks/counts/': { mine: 2, unclaimed: 5, overdue: 1 },
    })
    renderWithProviders(
      <Routes>
        <Route path="/" element={<InboxPage />} />
      </Routes>,
    )
    const list = await screen.findByRole('list', { name: 'আমার' })
    expect(within(list).getAllByRole('listitem')).toHaveLength(2)
    expect(within(list).getAllByRole('link', { name: 'APP-2026-000042' })[0]).toHaveAttribute(
      'href',
      '/approvals/t1',
    )
    expect(within(list).getByText('সময় পেরিয়েছে')).toBeInTheDocument()
    expect(within(list).getByText('সময় ঘনিয়ে এসেছে')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: /আমার/ })).toHaveTextContent('(২)')
    expect(screen.getByRole('tab', { name: /দাবিহীন/ })).toHaveTextContent('(৫)')
    expect(screen.queryByRole('tab', { name: 'সব' })).toBeNull() // no approval.view_all

    await userEvent.click(screen.getByRole('tab', { name: /দাবিহীন/ }))
    await userEvent.selectOptions(screen.getByLabelText('সময়সীমা'), 'RED')
    await userEvent.click(screen.getByRole('button', { name: 'প্রয়োগ' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        expect.stringMatching(/view=unclaimed.*sla=RED|sla=RED.*view=unclaimed/),
      ),
    )
  })

  it('can be filtered by every kind of application that still comes in', async () => {
    routeApi({
      'GET /workflow/approval-tasks/': page([]),
      'GET /workflow/approval-tasks/counts/': { mine: 0, unclaimed: 0, overdue: 0 },
    })
    renderWithProviders(<InboxPage />)
    const kinds = within(await screen.findByLabelText('ধরন'))
      .getAllByRole('option')
      .map((o) => (o as HTMLOptionElement).value)
    // the driver card is retired (ADR-X54)
    const expected = Object.keys(applicationWords.type).filter((k) => k !== 'DRIVER_CARD')
    expect(kinds).toEqual(expect.arrayContaining(expected))
  })

  it('shows the All tab only with approval.view_all, and an empty state', async () => {
    as(['page.approvals', 'approval.act', 'approval.view_all'])
    routeApi({
      'GET /workflow/approval-tasks/': page([]),
      'GET /workflow/approval-tasks/counts/': { mine: 0, unclaimed: 0, overdue: 0 },
    })
    renderWithProviders(<InboxPage />)
    expect(await screen.findByText('আপনার কোনো কাজ নেই।')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'সব' })).toBeInTheDocument()
  })
})

describe('Decision panel', () => {
  const open = (t: ApprovalTaskDetail) => {
    routeApi({
      'POST /workflow/approval-tasks/t1/approve/': t,
      'POST /workflow/approval-tasks/t1/reject/': t,
      'POST /workflow/approval-tasks/t1/claim/': t,
      'GET /workflow/approval-tasks/t1/escalation-targets/': [
        {
          user_id: 'u9',
          name_bn: 'জ্যেষ্ঠ',
          name_en: 'Senior',
          role_code: 'approver_higher_rank',
          role_name_bn: 'জ্যেষ্ঠ অনুমোদনকারী',
          role_name_en: 'Senior approver',
          rank: 60,
        },
      ],
      'POST /workflow/approval-tasks/t1/escalate/': t,
    })
    return renderWithProviders(<DecisionPanel task={t} />)
  }

  it('shows the gate failures before the click and keeps approve switched off', async () => {
    open(
      detail({
        gate_failures: [
          {
            gate: 'DOCS_VERIFIED',
            message_bn: 'সব নথি যাচাই করা হয়নি।',
            message_en: 'Not every required document has been verified.',
          },
        ],
      }),
    )
    expect(await screen.findByRole('alert')).toHaveTextContent('সব নথি যাচাই করা হয়নি।')
    await userEvent.click(screen.getByRole('button', { name: 'অনুমোদন' }))
    expect(screen.getByRole('button', { name: 'নিশ্চিত করুন' })).toBeDisabled()
  })

  it('approves with a comment once no gate is open', async () => {
    open(detail())
    await userEvent.click(screen.getByRole('button', { name: 'অনুমোদন' }))
    await userEvent.type(screen.getByLabelText('মন্তব্য (ঐচ্ছিক)'), 'ঠিক আছে')
    await userEvent.click(screen.getByRole('button', { name: 'নিশ্চিত করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/workflow/approval-tasks/t1/approve/',
        expect.objectContaining({
          method: 'POST',
          body: { comment: 'ঠিক আছে', limit_acknowledged: false },
        }),
      ),
    )
  })

  it('asks whether a manually typed chassis joins the master before the final approval', async () => {
    const review = {
      source: 'MANUAL',
      in_master: false,
      chassis_master_id: null,
      not_in_master: true,
      chassis_no: 'MAN-1',
      motor_no: 'MM-1',
      manufacturer_name_text: '',
      model_name: '',
      body_colour: '',
      manufacture_year: null,
      passenger_capacity: 4,
      edits: [],
      decision: '',
      decision_reason: '',
      needs_decision: true,
      manufacturers: [{ id: 'm1', name_bn: 'একমি', name_en: 'Acme' }],
    } as const
    open(detail({ step: { ...task().step, is_final: true }, chassis_review: review as never }))
    await userEvent.click(screen.getByRole('button', { name: 'অনুমোদন' }))
    const confirm = screen.getByRole('button', { name: 'নিশ্চিত করুন' })
    expect(confirm).toBeDisabled() // an answer is required
    await userEvent.click(screen.getByLabelText(bnApprovals.chassis.no))
    expect(confirm).toBeDisabled() // "no" needs a reason
    await userEvent.type(screen.getByLabelText(bnApprovals.chassis.reason), 'ব্যক্তিগত আমদানি')
    await waitFor(() => expect(confirm).toBeEnabled())
    await userEvent.click(screen.getByLabelText(bnApprovals.chassis.yes))
    expect(confirm).toBeDisabled() // "yes" needs a manufacturer
    await userEvent.selectOptions(screen.getByLabelText(bnApprovals.chassis.manufacturer), 'm1')
    await userEvent.click(confirm)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/workflow/approval-tasks/t1/approve/',
        expect.objectContaining({
          body: expect.objectContaining({
            chassis_decision: { add_to_master: true, manufacturer: 'm1' },
          }),
        }),
      ),
    )
  })

  it('reject needs both reasons of 20 characters and is only offered at the final step', async () => {
    const final = detail({ step: { ...task().step, is_final: true } })
    open(final)
    await userEvent.click(screen.getByRole('button', { name: 'প্রত্যাখ্যান' }))
    const confirm = screen.getByRole('button', { name: 'নিশ্চিত করুন' })
    expect(confirm).toBeDisabled()
    await userEvent.type(screen.getByLabelText('বাংলায় কারণ'), 'নথি অসম্পূর্ণ বলে আবেদন প্রত্যাখ্যাত')
    expect(confirm).toBeDisabled() // English reason still missing
    await userEvent.type(screen.getByLabelText('ইংরেজিতে কারণ'), 'too short')
    expect(confirm).toBeDisabled()
    await userEvent.type(screen.getByLabelText('ইংরেজিতে কারণ'), ' — documents incomplete')
    await waitFor(() => expect(confirm).toBeEnabled())
    await userEvent.click(confirm)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/workflow/approval-tasks/t1/reject/',
        expect.objectContaining({
          body: expect.objectContaining({ reason_en: 'too short — documents incomplete' }),
        }),
      ),
    )
  })

  it('a non-final step explains that rejecting is not possible and keeps confirm off', async () => {
    open(detail())
    await userEvent.click(screen.getByRole('button', { name: 'প্রত্যাখ্যান' }))
    expect(screen.getByText('শুধু শেষ ধাপেই আবেদন প্রত্যাখ্যান করা যায়।')).toBeInTheDocument()
    await userEvent.type(
      screen.getByLabelText('বাংলায় কারণ'),
      'এটি একটি যথেষ্ট দীর্ঘ কারণ বাংলায় লেখা',
    )
    await userEvent.type(
      screen.getByLabelText('ইংরেজিতে কারণ'),
      'this reason is long enough in English',
    )
    expect(screen.getByRole('button', { name: 'নিশ্চিত করুন' })).toBeDisabled()
  })

  it('escalation lists name, role and rank of the people it may go to', async () => {
    open(detail({ can_escalate: true }))
    await userEvent.click(screen.getByRole('button', { name: 'উচ্চতর পর্যায়ে পাঠান' }))
    const option = await screen.findByRole('option', { name: /জ্যেষ্ঠ.*জ্যেষ্ঠ অনুমোদনকারী.*পদক্রম ৬০/ })
    await userEvent.selectOptions(screen.getByLabelText('যাঁকে পাঠাবেন'), option)
    await userEvent.type(screen.getByLabelText('কেন উচ্চতর পর্যায়ে পাঠাচ্ছেন?'), 'জ্যেষ্ঠ সিদ্ধান্ত দরকার')
    await userEvent.click(screen.getByRole('button', { name: 'নিশ্চিত করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/workflow/approval-tasks/t1/escalate/',
        expect.objectContaining({ body: { to_user_id: 'u9', reason: 'জ্যেষ্ঠ সিদ্ধান্ত দরকার' } }),
      ),
    )
  })

  it('hides escalate and reassign without the permissions, and says so for a task that is not yours', async () => {
    const { unmount } = open(detail())
    expect(screen.queryByRole('button', { name: 'উচ্চতর পর্যায়ে পাঠান' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'অন্যজনকে দিন' })).toBeNull()
    unmount()
    open(detail({ can_act: false }))
    expect(screen.getByText('এই কাজ আপনার নয়।')).toBeInTheDocument()
  })

  it('a claimed task shows who holds it, a clarification shows what is awaited', async () => {
    open(
      detail({
        claimed_by: { id: 'u2', name_bn: 'করিম', name_en: 'Karim' },
        open_clarification: {
          id: 'c1',
          question: 'কোন গ্যারেজ?',
          asked_by: null,
          created_at: '2026-12-01T10:00:00+06:00',
          answer: '',
          answered_at: null,
        },
      }),
    )
    expect(screen.getByText('করিম দাবি করেছেন')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('কোন গ্যারেজ?')
  })
})

describe('Policy editor', () => {
  const policy: Policy = {
    id: 'p1',
    application_type: 'NEW',
    op_zone: null,
    zone_code: null,
    version: 1,
    is_active: true,
    name_bn: 'নতুন নিবন্ধন',
    name_en: 'New registration',
    steps: [
      {
        id: 's1',
        step_no: 1,
        name_bn: 'যাচাই',
        name_en: 'Review',
        role: 'reviewer',
        role_code: 'reviewer',
        role_name_bn: 'পর্যালোচক',
        role_name_en: 'Reviewer',
        mode: 'ANY_ONE',
        min_approvals: 1,
        sla_working_days: 5,
        gates: ['DOCS_VERIFIED'],
        allow_reject: false,
      },
    ],
  }
  const setup = (validate: unknown) => {
    as(['page.settings', 'settings.policies_manage'])
    routeApi({
      'GET /workflow/policies/': [policy],
      'GET /workflow/policies/roles/': {
        roles: [{ id: 'r1', code: 'reviewer', name_bn: 'পর্যালোচক', name_en: 'Reviewer', rank: 30 }],
        gates: ['DOCS_VERIFIED', 'FEE_PAID'],
      },
      'POST /workflow/policies/validate/': validate,
      'PUT /workflow/policies/p1/': policy,
    })
    return renderWithProviders(<PolicyEditorPage />)
  }

  it('lists policies as a chain of roles with their state', async () => {
    setup({ valid: true, issues: [] })
    const list = await screen.findByRole('list', { name: 'অনুমোদন নীতি' })
    expect(list).toHaveTextContent('নতুন নিবন্ধন')
    // the step numbers follow the language, like every other number
    expect(list).toHaveTextContent('১. পর্যালোচক')
    expect(within(list).getByText('চালু')).toBeInTheDocument()
  })

  it('shows the validation problems as you edit and keeps save off while any remain', async () => {
    setup({
      valid: false,
      issues: [
        {
          code: 'POLICY_GATE_UNKNOWN',
          step: 0,
          message_bn: 'অজানা শর্ত: MAGIC।',
          message_en: 'Unknown gate: MAGIC.',
        },
      ],
    })
    await userEvent.click(await screen.findByRole('button', { name: 'সম্পাদনা' }))
    const editor = await screen.findByRole('form', { name: 'নীতি সম্পাদনা' })
    expect(await within(editor).findByText('অজানা শর্ত: MAGIC।')).toBeInTheDocument()
    expect(within(editor).getByRole('button', { name: 'নীতি সংরক্ষণ' })).toBeDisabled()
    expect(
      within(editor).getByText('যেসব আবেদন ইতিমধ্যে চলছে সেগুলো আগের ধাপেই চলবে।'),
    ).toBeInTheDocument()
  })

  it('saves a valid policy', async () => {
    setup({ valid: true, issues: [] })
    await userEvent.click(await screen.findByRole('button', { name: 'সম্পাদনা' }))
    const editor = await screen.findByRole('form', { name: 'নীতি সম্পাদনা' })
    const save = within(editor).getByRole('button', { name: 'নীতি সংরক্ষণ' })
    await waitFor(() => expect(save).toBeEnabled())
    await userEvent.click(save)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/workflow/policies/p1/',
        expect.objectContaining({ method: 'PUT' }),
      ),
    )
  })

  it('names the kind of a fitness or change policy instead of showing another one', async () => {
    setup({ valid: true, issues: [] })
    await userEvent.click(await screen.findByRole('button', { name: 'সম্পাদনা' }))
    const type = within(await screen.findByRole('form', { name: 'নীতি সম্পাদনা' }))
      .getAllByRole('option')
      .map((o) => (o as HTMLOptionElement).value)
    expect(type).toEqual(
      expect.arrayContaining([
        'FITNESS_RENEWAL',
        'OWNER_CHANGE',
        'VEHICLE_CHANGE',
        'DRIVER_CHANGE',
      ]),
    )
  })

  it('hides the write buttons without settings.policies_manage', async () => {
    as(['page.settings'])
    routeApi({ 'GET /workflow/policies/': [policy] })
    renderWithProviders(<PolicyEditorPage />)
    await screen.findByRole('list', { name: 'অনুমোদন নীতি' })
    expect(screen.queryByRole('button', { name: 'নতুন নীতি' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'সম্পাদনা' })).toBeNull()
  })
})

describe('a task that is no longer open to the user', () => {
  it('says it is finished and links to the inbox, not that something went wrong', async () => {
    as(['approval.act'])
    mocks.apiFetch.mockRejectedValue(
      new ApiError({
        status: 404,
        type: 'not_found',
        code: 'not_found',
        messageBn: 'পাওয়া যায়নি।',
        messageEn: 'Not found.',
      }),
    )
    renderWithProviders(
      <Routes>
        <Route path="/approvals/:id" element={<TaskReviewPage />} />
      </Routes>,
      { route: '/approvals/t1' },
    )
    expect(await screen.findByText(bnApprovals.review.closed)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: bnApprovals.review.back })).toHaveAttribute(
      'href',
      '/approvals',
    )
  })

  it('says the decision is recorded after the officer’s own decision', async () => {
    as(['approval.act'])
    let decided = false
    const open = detail()
    mocks.apiFetch.mockImplementation((path: string, opts?: { method?: string }) => {
      if (opts?.method === 'POST') {
        decided = true
        return Promise.resolve(open)
      }
      if (!path.endsWith('/approval-tasks/t1/')) return new Promise(() => {}) // the side panels
      if (!decided)
        return Promise.resolve({ ...open, step: { ...open.step, gates: [] }, gates: [] })
      return Promise.reject(
        new ApiError({
          status: 404,
          type: 'not_found',
          code: 'not_found',
          messageBn: 'পাওয়া যায়নি।',
          messageEn: 'Not found.',
        }),
      )
    })
    renderWithProviders(
      <Routes>
        <Route path="/approvals/:id" element={<TaskReviewPage />} />
      </Routes>,
      { route: '/approvals/t1' },
    )
    await userEvent.click(await screen.findByRole('button', { name: bnApprovals.panel.claim }))
    expect(await screen.findByText(bnApprovals.review.decided)).toBeInTheDocument()
    expect(screen.queryByText(bnApprovals.review.closed)).toBeNull()
  })
})

describe('the inbox opens where the work is', () => {
  it.each([
    [{ mine: 0, unclaimed: 2, overdue: 0 }, 'unclaimed'],
    [{ mine: 1, unclaimed: 2, overdue: 0 }, 'mine'],
    [{ mine: 0, unclaimed: 0, overdue: 0 }, 'mine'],
  ] as const)('%o selects the %s tab', async (counts, tab) => {
    as(['approval.view'])
    routeApi({
      'GET /workflow/approval-tasks/': { count: 0, next: null, previous: null, results: [] },
      'GET /workflow/approval-tasks/counts/': counts,
    })
    renderWithProviders(<InboxPage />)
    await waitFor(() =>
      expect(screen.getByRole('tab', { selected: true })).toHaveTextContent(
        bnApprovals.inbox.tab[tab],
      ),
    )
  })
})

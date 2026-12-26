import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import loc from '@/locales/bn/committees.json'
import common from '@/locales/bn/common.json'
import { checkFile } from '@/shared/files/validation'
import { renderWithProviders } from '@/test/utils'
import { HomeGate } from '@/shared/layout/HomeGate'
import CommitteeInboxPage from './pages/CommitteeInboxPage'
import CommitteeRoundPage from './pages/CommitteeRoundPage'
import CommitteesPage from './pages/CommitteesPage'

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

const APPLICATION = {
  id: 'a1',
  application_no: 'MDA-2026-000001',
  type: 'MODEL_APPROVAL',
  state: 'UNDER_COMMITTEE_REVIEW',
  applicant_bn: 'রফিকুল ইসলাম',
  applicant_en: 'RAFIQUL ISLAM',
}
const ROUND = {
  id: 'r1',
  application: APPLICATION,
  committee: { id: 'c1', name_bn: 'মডেল কমিটি', name_en: 'Model committee' },
  purpose: 'DOCUMENTS',
  number: 1,
  status: 'OPEN',
  decision: '',
  opened_at: '2030-01-05T10:00:00+06:00',
  decided_at: null,
  my_vote: '',
}

function detail(over: Record<string, unknown> = {}) {
  return {
    ...ROUND,
    decision_remarks: '',
    my_remarks: '',
    needs_quota: false,
    quota: null,
    blockers: [],
    members: [
      {
        user: 'u1',
        name_bn: 'সভাপতি',
        name_en: 'Chair',
        role: 'CHAIR',
        counted: true,
        choice: '',
        remarks: '',
      },
    ],
    quorum: { percent: 50, members: 3, needed: 2, voted: 0, met: false, counts: {} },
    can: { vote: true, decide: false, secretary: false, visit: false },
    attachments: [],
    visits: [],
    checklists: [],
    review: {
      application_no: APPLICATION.application_no,
      type: 'MODEL_APPROVAL',
      state_label: { bn: 'কমিটির পর্যালোচনায়', en: 'Under committee review' },
      applicant: { name_bn: 'রফিকুল ইসলাম', name_en: '', nid: '1234567890' },
      sections: {},
      documents: [],
    },
    ...over,
  }
}

function as(permissions: string[]) {
  mocks.me = {
    data: { id: 'u', permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}

const page = () =>
  renderWithProviders(
    <Routes>
      <Route path="/committee/rounds/:id" element={<CommitteeRoundPage />} />
    </Routes>,
    { route: '/committee/rounds/r1' },
  )

beforeEach(() => mocks.apiFetch.mockReset())

describe('committees (X3.4)', () => {
  it('lists my rounds with a link to each', async () => {
    as(['page.committee'])
    mocks.apiFetch.mockResolvedValue({ results: [ROUND] })
    renderWithProviders(<CommitteeInboxPage />)
    expect(await screen.findByRole('link', { name: /MDA-2026-000001/ })).toHaveAttribute(
      'href',
      '/committee/rounds/r1',
    )
    expect(screen.getByText(loc.inbox.notVoted)).toBeInTheDocument()
    expect(String(mocks.apiFetch.mock.calls[0]![0])).toContain('status=OPEN')
  })

  it('offers the checklists once the visit is done (X18)', async () => {
    as(['page.committee', 'page.checklists', 'checklist.fill'])
    const visit = { id: 'v1', date: '2030-01-06', start_time: null, location: '', status: 'DONE' }
    mocks.apiFetch.mockImplementation((url?: string) =>
      Promise.resolve(
        url?.includes('committee-rounds')
          ? detail({ visits: [visit] })
          : url?.includes('options')
            ? { purposes: [], checklist_kinds: ['MODEL_TEST'], open: true }
            : { results: [] },
      ),
    )
    page()
    expect(await screen.findByRole('button', { name: /মডেল পরীক্ষা/ })).toBeEnabled()
  })

  it('shows the applicant in full and asks for remarks on a vote against', async () => {
    as(['page.committee', 'committee.vote'])
    mocks.apiFetch.mockResolvedValue(detail())
    const user = userEvent.setup()
    page()
    expect(await screen.findByText('1234567890')).toBeInTheDocument()
    const form = within(screen.getByRole('form', { name: loc.vote.title }))
    await user.click(form.getByRole('radio', { name: loc.choice.REJECT }))
    expect(form.getByRole('button', { name: loc.vote.cast })).toBeDisabled()
    await user.type(form.getByLabelText(loc.vote.remarks), 'weak brakes')
    await user.click(form.getByRole('button', { name: loc.vote.cast }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/committee-rounds/r1/vote/', {
        method: 'POST',
        body: { choice: 'REJECT', remarks: 'weak brakes' },
      }),
    )
    // no chair or secretary controls without that seat
    expect(screen.queryByText(loc.decide.title)).toBeNull()
    expect(screen.queryByText(loc.secretary.title)).toBeNull()
  })

  it('lets the chair decide only with the quorum, after a confirmation', async () => {
    as(['page.committee', 'committee.decide'])
    mocks.apiFetch.mockResolvedValue(
      detail({
        can: { vote: false, decide: true, secretary: false, visit: false },
        quorum: { percent: 50, members: 3, needed: 2, voted: 2, met: true, counts: {} },
      }),
    )
    const user = userEvent.setup()
    page()
    const section = within(await screen.findByRole('region', { name: loc.decide.title }))
    await user.click(section.getByRole('radio', { name: loc.choice.APPROVE }))
    await user.click(section.getByRole('button', { name: loc.decide.record }))
    await user.click(await screen.findByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/committee-rounds/r1/decide/', {
        method: 'POST',
        body: { decision: 'APPROVE', remarks: '', quota: null },
      }),
    )
  })

  it('asks the chair for the model quota with a final approval (X5.2)', async () => {
    as(['page.committee', 'committee.decide'])
    mocks.apiFetch.mockResolvedValue(
      detail({
        can: { vote: false, decide: true, secretary: false, visit: false },
        quorum: { percent: 50, members: 3, needed: 2, voted: 2, met: true, counts: {} },
        needs_quota: true,
      }),
    )
    const user = userEvent.setup()
    page()
    const section = within(await screen.findByRole('region', { name: loc.decide.title }))
    await user.click(section.getByRole('radio', { name: loc.choice.APPROVE }))
    const record = section.getByRole('button', { name: loc.decide.record })
    expect(record).toBeDisabled()
    await user.type(section.getByLabelText(loc.decide.quota), '৪০')
    await user.click(record)
    await user.click(await screen.findByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/committee-rounds/r1/decide/', {
        method: 'POST',
        body: { decision: 'APPROVE', remarks: '', quota: 40 },
      }),
    )
  })

  it('shows what blocks an approval and still lets the chair return (X5.2)', async () => {
    as(['page.committee', 'committee.decide'])
    mocks.apiFetch.mockResolvedValue(
      detail({
        can: { vote: false, decide: true, secretary: false, visit: false },
        quorum: { percent: 50, members: 3, needed: 2, voted: 2, met: true, counts: {} },
        blockers: [{ gate: 'VISIT_DONE', message_bn: 'পরিদর্শন বাকি', message_en: 'No visit' }],
      }),
    )
    const user = userEvent.setup()
    page()
    const section = within(await screen.findByRole('region', { name: loc.decide.title }))
    expect(section.getByText('পরিদর্শন বাকি')).toBeInTheDocument()
    await user.click(section.getByRole('radio', { name: loc.choice.APPROVE }))
    expect(section.getByRole('button', { name: loc.decide.record })).toBeDisabled()
    await user.click(section.getByRole('radio', { name: loc.choice.RETURN }))
    expect(section.getByRole('button', { name: loc.decide.record })).toBeEnabled()
  })

  it('lets the member-secretary record the visit from its day (X5.2)', async () => {
    as(['page.committee', 'committee.secretary'])
    mocks.apiFetch.mockResolvedValue(
      detail({
        can: { vote: false, decide: false, secretary: true, visit: true },
        visits: [
          { id: 'v1', status: 'SCHEDULED', date: '2020-01-05', start_time: null, location: 'x' },
        ],
      }),
    )
    const user = userEvent.setup()
    page()
    await user.click(await screen.findByRole('button', { name: loc.secretary.outcome.DONE }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/committee-rounds/r1/visit-outcome/', {
        method: 'POST',
        body: { status: 'DONE' },
      }),
    )
  })

  it('offers only people who can take the seat chosen', async () => {
    as(['committee.manage'])
    mocks.apiFetch.mockImplementation((path: string) =>
      path === '/licensing/committee-candidates/'
        ? Promise.resolve([
            {
              id: 'p1',
              name: 'সভাপতি হতে পারেন',
              email: 'a@c.local',
              organisation_kind: 'COMMITTEE',
              can_chair: true,
              can_be_secretary: true,
            },
            {
              id: 'p2',
              name: 'শুধু সদস্য',
              email: 'b@c.local',
              organisation_kind: 'DSCC',
              can_chair: false,
              can_be_secretary: true,
            },
          ])
        : Promise.resolve({
            results: [
              {
                id: 'c1',
                name_bn: 'মডেল কমিটি',
                name_en: 'Model committee',
                purpose: 'MODEL',
                is_active: true,
                members: [],
              },
            ],
          }),
    )
    const user = userEvent.setup()
    renderWithProviders(<CommitteesPage />)
    const form = within(await screen.findByRole('form', { name: loc.admin.addMember }))
    expect(await form.findByRole('option', { name: /b@c.local/ })).toBeInTheDocument()
    await user.selectOptions(form.getByLabelText(loc.admin.seat), 'CHAIR')
    expect(form.queryByRole('option', { name: /b@c.local/ })).toBeNull()
    await user.selectOptions(form.getByLabelText(loc.admin.person), 'p1')
    await user.click(form.getByRole('button', { name: loc.admin.addMember }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/committees/c1/members/', {
        method: 'POST',
        body: { user: 'p1', role: 'CHAIR' },
      }),
    )
  })

  // retiring ends every seat, so it asks first
  it('retires a committee only after the confirmation', async () => {
    as(['committee.manage'])
    const committee = {
      id: 'c1',
      name_bn: 'মডেল কমিটি',
      name_en: 'Model committee',
      purpose: 'MODEL',
      is_active: true,
      members: [],
    }
    mocks.apiFetch.mockImplementation((path: string) =>
      path === '/licensing/committee-candidates/'
        ? Promise.resolve([])
        : Promise.resolve({ results: [committee] }),
    )
    const user = userEvent.setup()
    renderWithProviders(<CommitteesPage />)
    await user.click(await screen.findByRole('button', { name: loc.admin.retire }))
    expect(screen.getByText(loc.admin.retireHelp)).toBeInTheDocument()
    const patched = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'PATCH')
    expect(patched()).toHaveLength(0)
    await user.click(screen.getByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(patched()[0]).toEqual([
        '/licensing/committees/c1/',
        { method: 'PATCH', body: { is_active: false } },
      ]),
    )
  })

  it('ends a seat only after the confirmation', async () => {
    as(['committee.manage'])
    const seat = {
      id: 's1',
      user_id: 'u9',
      name: 'Rahim',
      email: 'rahim@dscc.local',
      role: 'MEMBER',
      organisation_kind: 'DSCC',
    }
    const committee = {
      id: 'c1',
      name_bn: 'মডেল কমিটি',
      name_en: 'Model committee',
      purpose: 'MODEL',
      is_active: true,
      members: [seat],
    }
    mocks.apiFetch.mockImplementation((path: string) =>
      path === '/licensing/committee-candidates/'
        ? Promise.resolve([])
        : Promise.resolve({ results: [committee] }),
    )
    const user = userEvent.setup()
    renderWithProviders(<CommitteesPage />)
    await user.click(await screen.findByRole('button', { name: loc.admin.endSeat }))
    const writes = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method)
    const dialog = screen.getByRole('dialog')
    expect(dialog).toHaveTextContent('Rahim')
    expect(writes()).toHaveLength(0)
    await user.click(within(dialog).getByRole('button', { name: loc.admin.endSeat }))
    await waitFor(() => expect(writes()).toHaveLength(1))
  })

  it('shows an error, not the dashboard, when the rights cannot be read', async () => {
    mocks.me = { data: undefined, isError: true }
    renderWithProviders(
      <HomeGate>
        <p>dashboard</p>
      </HomeGate>,
    )
    expect(await screen.findByRole('alert')).toHaveTextContent(common.state.error)
    expect(screen.queryByText('dashboard')).not.toBeInTheDocument()
  })

  it('sends a member without the dashboard to the committee work', async () => {
    as(['page.committee'])
    renderWithProviders(
      <Routes>
        <Route
          path="/"
          element={
            <HomeGate>
              <p>dashboard</p>
            </HomeGate>
          }
        />
        <Route path="/committee" element={<p>committee home</p>} />
      </Routes>,
      { route: '/' },
    )
    expect(await screen.findByText('committee home')).toBeInTheDocument()
  })

  it('takes documents and pictures as minutes papers', () => {
    const file = (name: string, type: string) => ({ name, type, size: 10 })
    expect(checkFile(file('a.pdf', 'application/pdf'), 'COMMITTEE_FILE')).toBeNull()
    expect(checkFile(file('a.exe', 'application/x-msdownload'), 'COMMITTEE_FILE')).toBe('type')
  })
})

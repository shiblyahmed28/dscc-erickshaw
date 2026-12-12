import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/tags.json'
import { renderWithProviders } from '@/test/utils'
import TagsPage from './pages/TagsPage'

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
    data: { id: 'u', permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}

const BATCH = {
  id: 'b1',
  batch_no: 'TB-2026-0001',
  kind: 'CHASSIS_CHIP',
  supplier: 'Acme',
  key_id: 'K1',
  quantity: 50,
  status: 'ENCODED',
  simulated: false,
  note: '',
  exported_at: '2026-12-10T10:00:00+06:00',
  received_at: null,
  tag_count: 50,
  personalised_count: 0,
  created_at: '2026-12-10T09:00:00+06:00',
}
const TAG = {
  id: 't1',
  uid: '04DE5F1EACC040',
  epc: '',
  kind: 'CHASSIS_CHIP',
  status: 'PERSONALISED',
  batch: 'b1',
  batch_no: 'TB-2026-0001',
  simulated: false,
  last_counter: 61,
  tamper_state: 'CLOSED',
  bound_type: '',
  bound_id: null,
  bound_at: null,
  last_seen_at: '2026-12-11T10:00:00+06:00',
  created_at: '2026-12-10T09:00:00+06:00',
}
const EVENT = {
  id: 'e1',
  tag: 't1',
  uid: '04DE5F1EACC040',
  type: 'VERIFY_FAIL',
  source: 'API',
  actor_name: 'Rahim',
  at: '2026-12-11T10:00:00+06:00',
  place: 'Gulistan',
  reason: 'CLONE_BAD_CMAC',
  authentic: false,
  counter: 62,
  tamper: 'UNKNOWN',
  flags: [],
  context: {},
  data: {},
}
const OPTIONS = {
  kinds: ['CHASSIS_CHIP', 'PLATE_NFC', 'PLATE_UHF', 'BODY_UHF'],
  key_ids: ['K1'],
  suppliers: ['Acme'],
  keys_configured: true,
  simulator: false,
}
const page = (rows: unknown[]) => ({
  count: rows.length,
  next: null,
  previous: null,
  results: rows,
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path.startsWith('/tags/options/')) return Promise.resolve(OPTIONS)
    if (path.startsWith('/tags/batches/')) return Promise.resolve(page([BATCH]))
    if (path.startsWith('/tags/tags/')) return Promise.resolve(page([TAG]))
    if (path.startsWith('/tags/events/')) return Promise.resolve(page([EVENT]))
    return Promise.resolve({})
  })
  as(['tags.view', 'tags.manage_batches', 'tags.block', 'tags.verify'])
})

describe('TagsPage', () => {
  it('lists batches and offers the encoding file only to who manages batches', async () => {
    renderWithProviders(<TagsPage />)
    const table = await screen.findByRole('table', { name: bn.tabs.batches })
    expect(within(table).getByText('TB-2026-0001')).toBeInTheDocument()
    expect(within(table).getByRole('button', { name: bn.batches.export })).toBeInTheDocument()
    expect(within(table).getByRole('button', { name: bn.batches.import })).toBeInTheDocument()
  })

  it('hides the batch actions and the check tab without the rights', async () => {
    as(['tags.view'])
    renderWithProviders(<TagsPage />)
    const table = await screen.findByRole('table', { name: bn.tabs.batches })
    expect(within(table).queryByRole('button', { name: bn.batches.export })).toBeNull()
    expect(screen.queryByRole('button', { name: bn.batches.add })).toBeNull()
    expect(screen.queryByRole('tab', { name: bn.tabs.check })).toBeNull()
  })

  it('warns when the server has no keys and says so for the simulator', async () => {
    mocks.apiFetch.mockImplementation((path: string) =>
      path.startsWith('/tags/options/')
        ? Promise.resolve({ ...OPTIONS, keys_configured: false, simulator: true })
        : Promise.resolve(page([])),
    )
    renderWithProviders(<TagsPage />)
    expect(await screen.findByText(bn.batches.noKeys)).toBeInTheDocument()
    expect(screen.getByText(bn.batches.simulator)).toBeInTheDocument()
  })

  it('searches tags and blocks one only with a reason', async () => {
    const user = userEvent.setup()
    renderWithProviders(<TagsPage />)
    await user.click(await screen.findByRole('tab', { name: bn.tabs.tags }))
    const table = await screen.findByRole('table', { name: bn.tabs.tags })
    expect(within(table).getByText('04DE5F1EACC040')).toBeInTheDocument()
    expect(within(table).getByText('৬১')).toBeInTheDocument()
    await user.click(within(table).getByRole('button', { name: bn.tags.block }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog)
      .getAllByRole('button')
      .find((b) => b.textContent === bn.tags.block)
    expect(confirm).toBeDisabled()
    await user.type(within(dialog).getByRole('textbox'), 'copied plate')
    expect(confirm).toBeEnabled()
    await user.click(confirm as HTMLElement)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/tags/tags/t1/block/', {
        method: 'POST',
        body: { reason: 'copied plate' },
      }),
    )
  })

  it('shows a failed check with its reason in words, never the code alone', async () => {
    const user = userEvent.setup()
    renderWithProviders(<TagsPage />)
    await user.click(await screen.findByRole('tab', { name: bn.tabs.events }))
    const table = await screen.findByRole('table', { name: bn.tabs.events })
    expect(within(table).getByText(bn.reason.CLONE_BAD_CMAC)).toBeInTheDocument()
    expect(within(table).getByText(bn.eventType.VERIFY_FAIL)).toBeInTheDocument()
  })

  it('checks a tap and sends the address in the body, not in the address bar', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockImplementation((path: string, init?: { method?: string }) => {
      if (path === '/tags/verify/nfc/' && init?.method === 'POST')
        return Promise.resolve({
          outcome: 'FAIL',
          ok: false,
          reason: 'REPLAY',
          kind: 'CHASSIS_CHIP',
          uid: '04DE5F1EACC040',
          tag_id: 't1',
          tag_status: 'PERSONALISED',
          authentic: true,
          counter: 61,
          counter_ok: false,
          tamper: 'CLOSED',
          bound_type: '',
          bound_id: null,
          match: 'NOT_CHECKED',
          flags: [],
          blocked: false,
          event_id: 'e9',
        })
      if (path.startsWith('/tags/options/')) return Promise.resolve(OPTIONS)
      return Promise.resolve(page([]))
    })
    renderWithProviders(<TagsPage />)
    await user.click(await screen.findByRole('tab', { name: bn.tabs.check }))
    await user.type(await screen.findByLabelText(bn.check.url), 'https://x.test/t/c?k=K1&p=AA&m=BB')
    await user.click(screen.getByRole('button', { name: bn.check.run }))
    expect(await screen.findByText(bn.reason.REPLAY)).toBeInTheDocument()
    const call = mocks.apiFetch.mock.calls.find((c) => c[0] === '/tags/verify/nfc/')
    expect(call?.[0]).not.toContain('?')
    expect((call?.[1] as { body: { url: string } }).body.url).toContain('k=K1')
  })
})

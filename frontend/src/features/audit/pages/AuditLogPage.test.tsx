import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import AuditLogPage from './AuditLogPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const ROWS = [
  {
    id: 11,
    at: '2026-11-20T04:30:00Z',
    actor: { id: 'u1', email: 'officer@dscc.local' },
    actor_type: 'USER',
    action: 'CREATE',
    entity: 'core.file',
    entity_id: 'f-1',
    ip: '203.0.113.9',
    request_id: 'rid-1',
  },
  {
    id: 10,
    at: '2026-11-20T03:00:00Z',
    actor: null,
    actor_type: 'SYSTEM',
    action: 'ISSUE',
    entity: 'fleet.registration',
    entity_id: 'r-1',
    ip: null,
    request_id: '',
  },
]
const DETAIL = {
  ...ROWS[0],
  user_agent: 'pytest-agent',
  before: null,
  after: { status: 'NEW', nid: '<redacted>', sha256: 'abc' },
}

function answer(url: string) {
  if (url.startsWith('/core/audit-logs/11/')) return Promise.resolve(DETAIL)
  return Promise.resolve({ count: 2, next: null, previous: null, results: ROWS })
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation(answer)
})

const lastListUrl = () =>
  mocks.apiFetch.mock.calls
    .map((c) => c[0] as string)
    .filter((u) => u.includes('?'))
    .at(-1) ?? ''

describe('AuditLogPage', () => {
  it('lists audit rows with actor, action, entity and Bangla date/time', async () => {
    renderWithProviders(<AuditLogPage />)
    const table = await screen.findByRole('table', { name: 'অডিট লগ' })
    expect(within(table).getByText('officer@dscc.local')).toBeInTheDocument()
    expect(within(table).getByText('সিস্টেম')).toBeInTheDocument() // no actor -> System
    expect(within(table).getByText('তৈরি')).toBeInTheDocument() // CREATE in bn
    expect(within(table).getByText('core.file')).toBeInTheDocument()
    expect(within(table).getByText('২০ নভেম্বর ২০২৬, ১০:৩০')).toBeInTheDocument() // Asia/Dhaka
    expect(lastListUrl()).toContain('page=1')
  })

  it('applies filters to the API query and resets to page 1', async () => {
    renderWithProviders(<AuditLogPage />)
    await screen.findByRole('table')
    await userEvent.type(screen.getByLabelText('বিষয় (যেমন core.file)'), 'core.file')
    await userEvent.type(screen.getByLabelText('ব্যবহারকারী (ইমেইল)'), 'officer')
    await userEvent.selectOptions(screen.getByLabelText('কাজ'), 'CREATE')
    await userEvent.type(screen.getByLabelText('শুরুর তারিখ'), '2026-11-01')
    await userEvent.click(screen.getByRole('button', { name: 'খুঁজুন' }))
    await waitFor(() => expect(lastListUrl()).toContain('entity=core.file'))
    const query = new URLSearchParams(lastListUrl().split('?')[1])
    expect(Object.fromEntries(query)).toMatchObject({
      entity: 'core.file',
      actor: 'officer',
      action: 'CREATE',
      date_from: '2026-11-01',
      page: '1',
    })
    expect(query.has('date_to')).toBe(false) // empty filters are not sent

    // clearing returns to the unfiltered list (served from the query cache, so no new request is needed)
    await userEvent.click(screen.getByRole('button', { name: 'মুছে ফেলুন' }))
    expect(screen.getByLabelText('বিষয় (যেমন core.file)')).toHaveValue('')
    expect(screen.getByLabelText('কাজ')).toHaveValue('')
    expect(await screen.findByText('officer@dscc.local')).toBeInTheDocument()
  })

  it('opens a side sheet with the before/after diff and hides redacted values', async () => {
    renderWithProviders(<AuditLogPage />)
    await userEvent.click(await screen.findByText('core.file'))
    const sheet = await screen.findByRole('dialog')
    expect(await within(sheet).findByText('status')).toBeInTheDocument()
    expect(within(sheet).getByText('NEW')).toBeInTheDocument()
    expect(within(sheet).getByText('গোপন')).toBeInTheDocument() // nid redacted
    expect(within(sheet).queryByText('<redacted>')).toBeNull()
    expect(within(sheet).getByText('pytest-agent')).toBeInTheDocument()
    expect(within(sheet).getByText('rid-1')).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/core/audit-logs/11/')
  })

  it('shows an empty state and an error state', async () => {
    mocks.apiFetch.mockResolvedValueOnce({ count: 0, next: null, previous: null, results: [] })
    const { unmount } = renderWithProviders(<AuditLogPage />)
    expect(await screen.findByText('কোনো অডিট রেকর্ড পাওয়া যায়নি')).toBeInTheDocument()
    unmount()

    mocks.apiFetch.mockReset()
    mocks.apiFetch.mockRejectedValue(
      new ApiError({
        status: 403,
        type: 'permission',
        code: 'permission_denied',
        messageBn: 'অনুমতি নেই',
        messageEn: 'No permission',
        requestId: 'rid-403',
      }),
    )
    renderWithProviders(<AuditLogPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent('অনুমতি নেই')
  })
})

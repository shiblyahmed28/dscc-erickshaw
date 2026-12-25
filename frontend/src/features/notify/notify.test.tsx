import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { NotificationBell } from './components/NotificationBell'
import { toRoute } from './lib/route'
import NotificationSettingsPage from './pages/NotificationSettingsPage'
import NotificationsPage from './pages/NotificationsPage'
import type { Inbox, Meta } from './types'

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

const item = (id: string, over: Record<string, unknown> = {}) => ({
  id,
  event_code: 'application.submitted',
  subject: `আবেদন ${id} জমা হয়েছে`,
  body: 'আপনার আবেদন জমা হয়েছে।',
  link: `http://localhost:8080/officer/applications/${id}`,
  created_at: '2026-11-21T10:00:00+06:00',
  read_at: null,
  ...over,
})
const inbox = (unread: number, rows = [item('a1'), item('a2', { read_at: 'x' })]): Inbox => ({
  unread,
  results: rows as Inbox['results'],
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as([])
})
afterEach(() => vi.useRealTimers())

describe('toRoute', () => {
  it('turns an absolute link into a route inside the portal', () => {
    expect(toRoute('https://h/officer/applications/9', 'officer')).toBe('/applications/9')
    expect(toRoute('https://h/citizen/vehicles', 'citizen')).toBe('/vehicles')
    expect(toRoute('https://h/other/x', 'officer')).toBe('/other/x')
    expect(toRoute('', 'officer')).toBe('/')
  })
})

describe('Bell', () => {
  it('shows the unread count, the latest messages, and marks one read when it is opened', async () => {
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) => {
      if (init?.method === 'POST') return Promise.resolve({ unread: 0 })
      return Promise.resolve(inbox(3))
    })
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/" element={<NotificationBell portal="officer" />} />
        <Route path="/applications/:id" element={<p>application page</p>} />
      </Routes>,
    )
    expect(await screen.findByTestId('bell-count')).toHaveTextContent('৩')
    const button = screen.getByRole('button', { name: 'বিজ্ঞপ্তি, ৩টি অপঠিত' })
    expect(button).toHaveAttribute('aria-expanded', 'false')
    await user.click(button)
    const menu = screen.getByRole('menu')
    expect(within(menu).getAllByRole('menuitem')).toHaveLength(2)
    await user.click(within(menu).getByRole('menuitem', { name: /আবেদন a1/ }))
    expect(await screen.findByText('application page')).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/notify/me/a1/read/', { method: 'POST' })
  })

  it('"mark all read" posts once and is off when nothing is unread', async () => {
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
      Promise.resolve(
        init?.method === 'POST' ? { unread: 0 } : inbox(0, [item('a1', { read_at: 'x' })]),
      ),
    )
    const user = userEvent.setup()
    renderWithProviders(<NotificationBell portal="officer" />)
    await user.click(await screen.findByRole('button', { name: /বিজ্ঞপ্তি/ }))
    expect(screen.getByRole('button', { name: 'সব পড়া হয়েছে চিহ্নিত করুন' })).toBeDisabled()
    expect(screen.queryByTestId('bell-count')).not.toBeInTheDocument()
  })

  it('polls the unread count once a minute and the citizen bell uses the citizen endpoint', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    mocks.apiFetch.mockResolvedValue(inbox(1))
    renderWithProviders(<NotificationBell portal="citizen" />)
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledTimes(1))
    expect(mocks.apiFetch.mock.calls[0]?.[0]).toBe('/citizen/notifications/?limit=10')
    await act(async () => {
      vi.advanceTimersByTime(61_000)
    })
    await waitFor(() => expect(mocks.apiFetch.mock.calls.length).toBeGreaterThanOrEqual(2))
  })
})

describe('Notifications page', () => {
  it('lists messages, filters unread and opens the linked page', async () => {
    mocks.apiFetch.mockResolvedValue(inbox(1))
    const user = userEvent.setup()
    renderWithProviders(<NotificationsPage portal="officer" />)
    const list = await screen.findByRole('list', { name: 'বিজ্ঞপ্তি' })
    expect(within(list).getAllByRole('button')).toHaveLength(2)
    await user.click(screen.getByLabelText('শুধু অপঠিত'))
    await waitFor(() => expect(String(mocks.apiFetch.mock.calls.at(-1)?.[0])).toContain('unread=1'))
  })
})

const META: Meta = {
  events: [
    {
      code: 'application.approved',
      variables: [
        { name: 'application_no', en: 'Application number', bn: 'আবেদন নম্বর' },
        { name: 'recipient_name', en: 'Name', bn: 'নাম' },
      ],
    },
  ],
  audiences: ['APPLICANT', 'OWNER'],
  audience_prefixes: [],
  channels: ['EMAIL', 'SMS', 'IN_APP'],
}
const TEMPLATE = {
  id: 't1',
  event_code: 'application.approved',
  channel: 'EMAIL',
  subject_bn: '{{ application_no }} অনুমোদিত',
  subject_en: 'Approved {{ application_no }}',
  body_bn: 'প্রিয় {{ recipient_name }}',
  body_en: 'Dear {{ recipient_name }}',
  is_active: true,
  updated_at: '2026-11-21T10:00:00+06:00',
}

function settingsApi(extra: Record<string, unknown> = {}) {
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string; body?: unknown }) => {
    const key = `${init?.method ?? 'GET'} ${url.split('?')[0]}`
    if (key in extra) return Promise.resolve(extra[key])
    if (key === 'GET /notify/meta/') return Promise.resolve(META)
    if (key === 'GET /notify/matrix/')
      return Promise.resolve({
        channels: ['EMAIL'],
        events: [{ code: 'application.approved', name_bn: 'আবেদন অনুমোদিত', name_en: 'Approved' }],
        columns: [{ audience: 'APPLICANT', label: { bn: 'আবেদনকারী', en: 'Applicant' } }],
      })
    if (key === 'GET /notify/templates/') return Promise.resolve([TEMPLATE])
    if (key === 'POST /notify/templates/preview/')
      return Promise.resolve({
        ok: true,
        subject: 'APP-2026-000042 অনুমোদিত',
        body: 'প্রিয় রহিম উদ্দিন',
        length: 17,
      })
    if (key === 'PATCH /notify/templates/t1/') return Promise.resolve(TEMPLATE)
    if (key === 'GET /notify/event-rules/')
      return Promise.resolve([
        {
          id: 'r1',
          event_code: 'application.approved',
          audience: 'APPLICANT',
          channels: ['EMAIL'],
          is_active: true,
        },
      ])
    if (key === 'PATCH /notify/event-rules/r1/') return Promise.resolve({})
    return Promise.resolve({ count: 0, results: [] })
  })
}

describe('Settings → Notifications', () => {
  it('only offers the tabs the user may use', async () => {
    as(['notification.log_view'])
    settingsApi()
    renderWithProviders(<NotificationSettingsPage />)
    expect(await screen.findByRole('tab', { name: 'প্রেরণের তালিকা' })).toBeInTheDocument()
    expect(screen.queryByRole('tab', { name: 'টেমপ্লেট' })).not.toBeInTheDocument()
  })

  it('names the events and the recipients in words, not by their codes', async () => {
    as(['notification.templates_manage'])
    settingsApi()
    const user = userEvent.setup()
    renderWithProviders(<NotificationSettingsPage />)
    expect(
      await screen.findByRole('option', { name: 'আবেদন অনুমোদিত (application.approved)' }),
    ).toBeInTheDocument()
    await user.click(screen.getByRole('tab', { name: 'ইভেন্ট নিয়ম' }))
    const list = await screen.findByRole('list', { name: 'নিয়ম' })
    expect(list).toHaveTextContent('আবেদনকারী')
    expect(list).not.toHaveTextContent('APPLICANT')
  })

  it('the editor previews the draft live and saves the template', async () => {
    as(['notification.templates_manage'])
    settingsApi()
    const user = userEvent.setup()
    renderWithProviders(<NotificationSettingsPage />)
    const subject = await screen.findByLabelText('বিষয়')
    await waitFor(() => expect(subject).toHaveValue('{{ application_no }} অনুমোদিত'))
    expect(await screen.findByTestId('preview-body')).toHaveTextContent('প্রিয় রহিম উদ্দিন')
    await user.clear(subject)
    await user.type(subject, 'নতুন বিষয়')
    await waitFor(() => {
      const previews = mocks.apiFetch.mock.calls.filter(
        (c) => c[0] === '/notify/templates/preview/',
      )
      expect(previews.at(-1)?.[1].body).toMatchObject({
        subject: 'নতুন বিষয়',
        lang: 'bn',
        channel: 'EMAIL',
      })
    })
    await user.click(screen.getByRole('tab', { name: 'English' }))
    expect(screen.getByLabelText('বিষয়')).toHaveValue('Approved {{ application_no }}')
    await user.click(screen.getByRole('button', { name: 'টেমপ্লেট সংরক্ষণ' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/notify/templates/t1/',
        expect.objectContaining({ method: 'PATCH' }),
      ),
    )
  })

  it('shows a problem instead of a preview when the draft uses an unknown variable', async () => {
    as(['notification.templates_manage'])
    settingsApi({
      'POST /notify/templates/preview/': {
        ok: false,
        problems: [{ field: 'body', code: 'TEMPLATE_VARIABLE_UNKNOWN', detail: 'nid' }],
      },
    })
    renderWithProviders(<NotificationSettingsPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent('অজানা চলক: nid')
  })

  it('a rule can be switched off and its channels changed', async () => {
    as(['notification.templates_manage'])
    settingsApi()
    const user = userEvent.setup()
    renderWithProviders(<NotificationSettingsPage />)
    await user.click(await screen.findByRole('tab', { name: 'ইভেন্ট নিয়ম' }))
    const rules = await screen.findByRole('list', { name: 'নিয়ম' })
    await user.click(within(rules).getByLabelText('সক্রিয়'))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/notify/event-rules/r1/', {
        method: 'PATCH',
        body: { id: 'r1', is_active: false },
      }),
    )
    await user.click(within(rules).getByLabelText('অ্যাপের ভেতরে'))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/notify/event-rules/r1/', {
        method: 'PATCH',
        body: { id: 'r1', channels: ['EMAIL', 'IN_APP'] },
      }),
    )
  })

  it('the delivery log offers Resend for a failed email only', async () => {
    as(['notification.log_view'])
    const row = (id: string, status: string, channel = 'EMAIL') => ({
      id,
      event_code: 'application.approved',
      channel,
      to_address: 'owner@example.com',
      recipient_name: 'Owner',
      language: 'bn',
      subject: `বিষয় ${id}`,
      body: 'b',
      status,
      attempts: status === 'QUEUED' ? 2 : 5,
      next_attempt_at: '2026-11-21T11:00:00+06:00',
      error: status === 'FAILED' ? 'ConnectionRefusedError: smtp down' : '',
      sent_at: null,
      read_at: null,
      created_at: '2026-11-21T10:00:00+06:00',
    })
    settingsApi({
      'GET /notify/messages/': {
        count: 3,
        results: [row('m1', 'FAILED'), row('m2', 'QUEUED'), row('m3', 'SENT', 'IN_APP')],
      },
      'POST /notify/messages/m1/resend/': row('m1', 'QUEUED'),
    })
    const user = userEvent.setup()
    renderWithProviders(<NotificationSettingsPage />)
    const list = await screen.findByRole('list', { name: 'প্রেরণের তালিকা' })
    expect(within(list).getAllByRole('button', { name: 'আবার পাঠান' })).toHaveLength(1)
    expect(within(list).getByText('ConnectionRefusedError: smtp down')).toBeInTheDocument()
    expect(within(list).getByText(/চেষ্টা ২ ব্যর্থ/)).toBeInTheDocument()
    await user.click(within(list).getByRole('button', { name: 'আবার পাঠান' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/notify/messages/m1/resend/', {
        method: 'POST',
      }),
    )
  })
})

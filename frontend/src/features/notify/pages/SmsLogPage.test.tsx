import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import SmsLogPage from './SmsLogPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const ROWS = [
  {
    id: 21,
    event_code: 'application.approved',
    purpose: 'EVENT',
    to_number: '+8801712345678',
    sender: 'DSCC',
    text: 'DSCC: App AP-2026-001234 approved.',
    is_otp: false,
    status: 'SENT',
    attempts: 1,
    provider_response: 'Message sent successfully.',
    error: '',
    next_attempt_at: null,
    sent_at: '2026-12-05T10:05:00Z',
    created_at: '2026-12-05T10:05:00Z',
  },
  {
    id: 22,
    event_code: 'iam.otp',
    purpose: 'OTP',
    to_number: '+8801812345678',
    sender: 'DSCC',
    text: 'OTP (hidden)',
    is_otp: true,
    status: 'FAILED_PROVIDER',
    attempts: 1,
    provider_response: 'Wrong username or API-Key',
    error: '',
    next_attempt_at: null,
    sent_at: null,
    created_at: '2026-12-05T09:00:00Z',
  },
]

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue({ count: 2, next: null, previous: null, results: ROWS })
})

const lastListUrl = () =>
  mocks.apiFetch.mock.calls
    .map((c) => c[0] as string)
    .filter((u) => u.includes('sms-messages'))
    .at(-1) ?? ''

describe('SmsLogPage (X8.2)', () => {
  it('lists the messages with the phone in full and the state', async () => {
    renderWithProviders(<SmsLogPage />)
    const table = await screen.findByRole('table', { name: 'এসএমএস লগ' })
    expect(within(table).getByText('+8801712345678')).toBeInTheDocument() // ADR-X01: no masking
    expect(within(table).getByText('পাঠানো হয়েছে')).toBeInTheDocument() // SENT in bn
    expect(within(table).getByText('প্রদানকারী প্রত্যাখ্যান করেছে')).toBeInTheDocument()
    expect(within(table).getByText('application.approved')).toBeInTheDocument()
    expect(within(table).getByText('Message sent successfully.')).toBeInTheDocument()
    expect(lastListUrl()).toContain('page=1')
  })

  it('shows the text of a one-time code as hidden', async () => {
    renderWithProviders(<SmsLogPage />)
    const table = await screen.findByRole('table')
    expect(within(table).getByText('OTP (hidden)')).toBeInTheDocument()
  })

  it('filters by the event, the state and the phone number', async () => {
    renderWithProviders(<SmsLogPage />)
    await screen.findByRole('table')
    await userEvent.type(screen.getByLabelText('ঘটনার কোড'), 'application.approved')
    await userEvent.selectOptions(screen.getByLabelText('অবস্থা'), 'SENT')
    await userEvent.type(screen.getByLabelText('মোবাইল নম্বর'), '1712345678')
    await userEvent.click(screen.getByRole('button', { name: 'ছাঁকুন' }))
    await waitFor(() => expect(lastListUrl()).toContain('event_code=application.approved'))
    const query = new URLSearchParams(lastListUrl().split('?')[1])
    expect(Object.fromEntries(query)).toMatchObject({
      event_code: 'application.approved',
      status: 'SENT',
      recipient: '1712345678',
      page: '1',
    })
  })

  it('can show the one-time codes only', async () => {
    renderWithProviders(<SmsLogPage />)
    await screen.findByRole('table')
    await userEvent.selectOptions(screen.getByLabelText('এককালীন কোড'), '1')
    await userEvent.click(screen.getByRole('button', { name: 'ছাঁকুন' }))
    await waitFor(() => expect(lastListUrl()).toContain('otp=1'))
  })

  it('shows an empty state and an error state', async () => {
    mocks.apiFetch.mockResolvedValueOnce({ count: 0, next: null, previous: null, results: [] })
    const { unmount } = renderWithProviders(<SmsLogPage />)
    expect(await screen.findByText('এখনও কোনো টেক্সট বার্তা নেই।')).toBeInTheDocument()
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
    renderWithProviders(<SmsLogPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent('অনুমতি নেই')
  })
})

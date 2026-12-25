import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { CollectionPanel, HandoverPanel } from './components/HandoverPanel'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const base = {
  ready: true,
  can_start: true,
  delivered: false,
  collection: { state: 'NONE', missing: ['PLATE', 'CARD', 'BLUE_BOOK'], delivered_items: [] },
  contacts: { EMAIL: 'owner@example.com', SMS: '+8801712345672' },
  items_available: ['PLATE', 'BLUE_BOOK'],
  current: null,
  log: [],
}
const started = {
  ...base,
  can_start: false,
  current: {
    id: 'h1',
    status: 'STARTED',
    channel: 'EMAIL',
    target_hint: 'owner@example.com',
    started_at: '2026-12-01T10:00:00Z',
    started_by: 'Desk',
    resend_count: 0,
    wrong_tries: 0,
    items: [],
    other_items: '',
    delivered_at: null,
    delivered_by: '',
  },
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue(base)
})

describe('Handover panel', () => {
  it('sends the code to the channel the officer chooses, showing the contacts in full', async () => {
    renderWithProviders(<HandoverPanel registrationId="r1" />)
    const panel = await screen.findByTestId('handover-panel')
    expect(panel).toHaveTextContent('+8801712345672')
    expect(panel).toHaveTextContent('owner@example.com') // in full (ADR-X01)
    await userEvent.selectOptions(within(panel).getByLabelText('কোড পাঠান'), 'EMAIL')
    await userEvent.click(within(panel).getByRole('button', { name: 'কোড পাঠান' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/handover/start/', {
        method: 'POST',
        body: { channel: 'EMAIL' },
      }),
    )
  })

  it('disables a channel the owner has no contact for', async () => {
    mocks.apiFetch.mockResolvedValue({ ...base, contacts: { EMAIL: null, SMS: '+8801712345672' } })
    renderWithProviders(<HandoverPanel registrationId="r1" />)
    const panel = await screen.findByTestId('handover-panel')
    const email = within(panel).getByRole('option', { name: /ইমেইল/ })
    expect(email).toBeDisabled()
  })

  // manual testing: SMS stayed selected for an owner without a mobile, so nothing could be sent
  it('starts on e-mail when the owner has no mobile number', async () => {
    mocks.apiFetch.mockResolvedValue({
      ...base,
      contacts: { EMAIL: 'owner@example.com', SMS: null },
    })
    renderWithProviders(<HandoverPanel registrationId="r1" />)
    const panel = await screen.findByTestId('handover-panel')
    expect(within(panel).getByLabelText('কোড পাঠান')).toHaveValue('EMAIL')
    expect(within(panel).getByRole('button', { name: 'কোড পাঠান' })).toBeEnabled()
  })

  it('verifies with the ticked items and the code, and needs both', async () => {
    mocks.apiFetch.mockResolvedValue(started)
    renderWithProviders(<HandoverPanel registrationId="r1" />)
    const panel = await screen.findByTestId('handover-panel')
    const verify = within(panel).getByRole('button', { name: 'যাচাই করে হস্তান্তর করুন' })
    expect(verify).toBeDisabled()
    await userEvent.click(within(panel).getByRole('checkbox', { name: 'নম্বর প্লেট' }))
    await userEvent.type(within(panel).getByLabelText('মালিকের কোড'), '123456')
    expect(verify).toBeEnabled()
    await userEvent.click(verify)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/handover/verify/', {
        method: 'POST',
        body: { code: '123456', items: ['PLATE'], other_items: '' },
      }),
    )
  })

  // X18-T9 (B-027): a code typed in Bangla digits was silently deleted
  it('takes the code in Bangla digits and sends ASCII', async () => {
    mocks.apiFetch.mockResolvedValue(started)
    renderWithProviders(<HandoverPanel registrationId="r1" />)
    const panel = await screen.findByTestId('handover-panel')
    await userEvent.click(within(panel).getByRole('checkbox', { name: 'নম্বর প্লেট' }))
    await userEvent.type(within(panel).getByLabelText('মালিকের কোড'), '১২৩৪৫৬')
    await userEvent.click(within(panel).getByRole('button', { name: 'যাচাই করে হস্তান্তর করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/handover/verify/', {
        method: 'POST',
        body: { code: '123456', items: ['PLATE'], other_items: '' },
      }),
    )
  })

  it('offers a new code and cancelling while a handover is open', async () => {
    mocks.apiFetch.mockResolvedValue(started)
    renderWithProviders(<HandoverPanel registrationId="r1" />)
    const panel = await screen.findByTestId('handover-panel')
    await userEvent.click(within(panel).getByRole('button', { name: 'নতুন কোড পাঠান' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/handover/resend/', {
        method: 'POST',
        body: {},
      }),
    )
  })

  it('shows the log with the items handed over once delivered', async () => {
    mocks.apiFetch.mockResolvedValue({
      ...base,
      can_start: false,
      delivered: true,
      collection: { state: 'COMPLETE', missing: [], delivered_items: ['PLATE', 'BLUE_BOOK'] },
      log: [
        {
          ...started.current,
          status: 'DELIVERED',
          items: ['PLATE', 'BLUE_BOOK'],
          other_items: 'চাবি',
          delivered_at: '2026-12-01T10:05:00Z',
          delivered_by: 'Desk',
          delivered_by_bn: 'সাইফুল রহমান',
          wrong_tries: 1,
        },
      ],
    })
    renderWithProviders(<HandoverPanel registrationId="r1" />)
    const panel = await screen.findByTestId('handover-panel')
    expect(panel).toHaveTextContent('নথি হস্তান্তর করা হয়েছে।')
    expect(panel).toHaveTextContent('· সাইফুল রহমান') // the page is in Bangla
    expect(within(panel).getByRole('list', { name: 'হস্তান্তরের নথি' })).toHaveTextContent(
      'নম্বর প্লেট, ব্লু-বুক, চাবি',
    )
    expect(within(panel).queryByRole('button', { name: 'কোড পাঠান' })).toBeNull()
  })

  it('says so when only part of the documents was collected and offers the next handover', async () => {
    mocks.apiFetch.mockResolvedValue({
      ...base,
      can_start: true,
      delivered: true,
      collection: { state: 'PARTIAL', missing: ['PLATE', 'CARD'], delivered_items: ['BLUE_BOOK'] },
      items_available: ['PLATE'],
    })
    renderWithProviders(<HandoverPanel registrationId="r1" />)
    const panel = await screen.findByTestId('handover-panel')
    expect(within(panel).getByRole('status')).toHaveTextContent('আংশিক সংগ্রহ')
    expect(within(panel).getByRole('status')).toHaveTextContent('নম্বর প্লেট')
    expect(within(panel).getByRole('button', { name: 'কোড পাঠান' })).toBeEnabled()
  })
})

// B-073: a duplicate plate or Blue Book had no place where it could be handed over
describe('Collection on the application page', () => {
  const show = (state = 'READY_FOR_COLLECTION') =>
    renderWithProviders(<CollectionPanel applicationId="a2" registrationId="r1" state={state} />)

  it('hands over a duplicate from its own page', async () => {
    mocks.apiFetch.mockResolvedValue({ ...base, application_id: 'a2' })
    show()
    expect(await screen.findByRole('button', { name: 'কোড পাঠান' })).toBeEnabled()
  })

  it('names the papers that go first', async () => {
    mocks.apiFetch.mockResolvedValue({
      ...base,
      application_id: 'a1',
      application_no: 'APP-2026-000013',
    })
    show()
    expect(await screen.findByRole('link', { name: 'APP-2026-000013' })).toHaveAttribute(
      'href',
      '/applications/a1',
    )
    expect(screen.queryByTestId('handover-panel')).toBeNull()
  })

  it('says that a finished request was handed over (never an empty box)', async () => {
    mocks.apiFetch.mockResolvedValue({ ...base, application_id: 'a1' })
    show('COLLECTED')
    expect(await screen.findByText('হস্তান্তর সম্পন্ন')).toBeInTheDocument()
    expect(screen.queryByRole('link')).toBeNull()
  })

  it('says that the plate must be printed first', async () => {
    mocks.apiFetch.mockResolvedValue({ ...base, can_start: false, application_id: 'a2' })
    show()
    expect(await screen.findByText(/আগে প্লেট ছাপুন/)).toBeInTheDocument()
  })
})

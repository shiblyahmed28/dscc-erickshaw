import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { FULL_FORM, makeDraft } from '../fixtures'
import ApplicationsPage from './ApplicationsPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const ROW = {
  id: 'a1',
  application_no: 'APP-2026-000001',
  type: 'NEW',
  channel: 'COUNTER',
  state: 'UNDER_DSCC_VERIFICATION',
  flags: ['OVER_NID_LIMIT'],
  op_zone: 'z3',
  op_zone_code: 'Z3',
  colour_hex: '#7B4BC4',
  owner_name_bn: 'রহিম উদ্দিন',
  owner_name_en: 'RAHIM',
  chassis_no: 'WCH1',
  submitted_at: '2026-11-20T10:00:00Z',
  sla_due_on: '2027-01-12',
  created_at: '',
  updated_at: '',
}

function setup(perms: string[], rows: unknown[] = [ROW]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (url.startsWith('/workflow/applications/'))
      return Promise.resolve({ count: 1, next: null, previous: null, results: rows })
    if (url.startsWith('/workflow/drafts/?mine'))
      return Promise.resolve([makeDraft(['owner'], { form_data: FULL_FORM })])
    if (url === '/workflow/drafts/' && init?.method === 'POST') return Promise.resolve(makeDraft())
    if (
      ['/workflow/drafts/d1/sell/', '/workflow/drafts/legacy/'].includes(url) &&
      init?.method === 'POST'
    )
      return Promise.resolve(makeDraft())
    return Promise.resolve([])
  })
  return renderWithProviders(
    <Routes>
      <Route path="/" element={<ApplicationsPage />} />
      <Route path="/applications/drafts/:id/:step" element={<p>wizard opened</p>} />
    </Routes>,
  )
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('ApplicationsPage', () => {
  it('lists applications with state, zone, flags and the decision date', async () => {
    setup(['page.applications', 'application.view'])
    const table = await screen.findByRole('table', { name: 'আবেদনসমূহ' })
    expect(within(table).getByRole('link', { name: 'APP-2026-000001' })).toHaveAttribute(
      'href',
      '/applications/a1',
    )
    expect(within(table).getByText('ডিএসসিসি যাচাই চলছে')).toBeInTheDocument()
    expect(within(table).getByText('এনআইডি সীমা ছাড়িয়েছে')).toBeInTheDocument()
    expect(within(table).getByText('অঞ্চল ৩')).toBeInTheDocument()
    expect(within(table).getByText('১২ জানুয়ারি ২০২৭')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'নতুন কাউন্টার আবেদন' })).toBeNull() // no create_counter
    expect(screen.queryByRole('tab', { name: 'আমার খসড়া' })).toBeNull()
  })

  it('names the link of an application that has no number yet', async () => {
    setup(['page.applications'], [{ ...ROW, application_no: '', state: 'WITHDRAWN' }])
    const link = await screen.findByRole('link', { name: 'এখনও নম্বর হয়নি' })
    expect(link).toHaveAttribute('href', '/applications/a1')
  })

  it('starts a draft of the chosen type and opens the wizard', async () => {
    setup(['page.applications', 'application.create_counter'])
    await userEvent.click(await screen.findByRole('button', { name: 'নতুন কাউন্টার আবেদন' }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByLabelText(/রাস্তায় চলমান একটি ই-রিকশা/))
    await userEvent.type(within(dialog).getByLabelText('নাম (ইংরেজি)'), 'RAHIM UDDIN')
    await userEvent.type(within(dialog).getByLabelText('মোবাইল নম্বর'), '01712344521')
    await userEvent.type(within(dialog).getByLabelText('কাগজের রসিদ নম্বর'), 'R-501')
    await userEvent.click(within(dialog).getByRole('button', { name: 'ফি নিন ও নম্বর দিন' }))
    expect(await screen.findByText('wizard opened')).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/drafts/', {
      method: 'POST',
      body: {
        type: 'REGULARISE',
        basic: { name_bn: '', name_en: 'RAHIM UDDIN', mobile: '01712344521', email: '' },
      },
    })
    expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/drafts/d1/sell/', {
      method: 'POST',
      body: { method: 'COUNTER', receipt_no: 'R-501' },
    })
  })

  it('a paper form sold before the system needs the permission and a remark', async () => {
    setup(['page.applications', 'application.create_counter'])
    await userEvent.click(await screen.findByRole('button', { name: 'নতুন কাউন্টার আবেদন' }))
    const plain = await screen.findByRole('dialog')
    expect(within(plain).queryByLabelText(/কাগজের ফরম/)).toBeNull() // no form.mark_legacy_paid
  })

  it('marks a legacy form with a remark', async () => {
    setup(['page.applications', 'application.create_counter', 'form.mark_legacy_paid'])
    await userEvent.click(await screen.findByRole('button', { name: 'নতুন কাউন্টার আবেদন' }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.type(within(dialog).getByLabelText('মোবাইল নম্বর'), '01712344521')
    await userEvent.click(within(dialog).getByLabelText(/কাগজের ফরম/))
    await userEvent.type(within(dialog).getByLabelText('মন্তব্য (আবশ্যক)'), 'Receipt book 12')
    await userEvent.click(
      within(dialog).getByRole('button', { name: 'পরিশোধিত চিহ্নিত করে নম্বর দিন' }),
    )
    expect(await screen.findByText('wizard opened')).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/drafts/legacy/', {
      method: 'POST',
      body: expect.objectContaining({ type: 'NEW', remark: 'Receipt book 12' }),
    })
  })

  it('"My drafts" shows progress and resumes the wizard', async () => {
    setup(['page.applications', 'application.create_counter'])
    await userEvent.click(await screen.findByRole('tab', { name: 'আমার খসড়া' }))
    const list = await screen.findByRole('list', { name: 'আমার খসড়া' })
    expect(list).toHaveTextContent('APP-2026-000007')
    expect(list).toHaveTextContent('রহিম উদ্দিন')
    expect(list).toHaveTextContent('ধাপ ১ / ৬')
    expect(within(list).getByRole('link', { name: 'চালিয়ে যান' })).toHaveAttribute(
      'href',
      '/applications/drafts/d1',
    )
  })

  it('discarding a draft needs a reason', async () => {
    setup(['page.applications', 'application.create_counter'])
    await userEvent.click(await screen.findByRole('tab', { name: 'আমার খসড়া' }))
    await userEvent.click(await screen.findByRole('button', { name: 'বাতিল করুন' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByRole('button', { name: 'বাতিল করুন' })).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText(/কারণ/), 'Applicant left')
    await userEvent.click(within(dialog).getByRole('button', { name: 'বাতিল করুন' }))
    await waitFor(() =>
      expect(
        mocks.apiFetch.mock.calls.some(
          (c) => String(c[0]).endsWith('/withdraw/') && c[1]?.body?.reason === 'Applicant left',
        ),
      ).toBe(true),
    )
  })
})

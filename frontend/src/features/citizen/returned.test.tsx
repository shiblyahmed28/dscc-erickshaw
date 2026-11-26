import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import ApplicationDetailPage from './pages/ApplicationDetailPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => ({ data: undefined, isError: false }),
}))
vi.mock('@/shared/files/FileUpload', () => ({
  FileUpload: ({ onUploaded }: { onUploaded?: (f: { id: string }) => void }) => (
    <button type="button" onClick={() => onUploaded?.({ id: 'file-1' })}>
      upload-stub
    </button>
  ),
}))

const STEP = { saved: true, valid: true, errors: [], warnings: [] }
const APP = (over: Record<string, unknown> = {}) => ({
  id: 'a1',
  application_no: 'APP-2026-000009',
  type: 'NEW',
  state: 'UNDER_DSCC_VERIFICATION',
  op_zone: null,
  op_zone_code: null,
  colour_hex: null,
  owner_name_bn: '',
  owner_name_en: '',
  chassis_no: 'CH9',
  submitted_at: '2026-12-01T10:00:00+06:00',
  sla_due_on: '2026-12-31',
  created_at: '2026-12-01T10:00:00+06:00',
  updated_at: '2026-12-01T10:00:00+06:00',
  form_data: {},
  documents: [],
  vehicle_id: null,
  can_edit: false,
  can_withdraw: false,
  open_clarifications: [],
  return_reason: '',
  can_resubmit: false,
  form_fee: null,
  valid: true,
  steps: {
    owner: STEP,
    vehicle: STEP,
    zone_garage: STEP,
    drivers: STEP,
    documents: STEP,
    declaration: STEP,
  },
  ...over,
})

function open(map: Record<string, unknown>) {
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    const key = `${init?.method ?? 'GET'} ${url.split('?')[0]}`
    if (key in map) return Promise.resolve(map[key])
    if (url.includes('/timeline/')) return Promise.resolve([])
    return Promise.reject(new Error(`unexpected ${key}`))
  })
  return renderWithProviders(
    <Routes>
      <Route path="/applications/:id" element={<ApplicationDetailPage />} />
    </Routes>,
    { route: '/applications/a1' },
  )
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('Questions and corrections', () => {
  it('shows the office question and sends the answer with the attached file', async () => {
    open({
      'GET /citizen/applications/a1/': APP({
        open_clarifications: [
          { id: 'c1', question: 'কোন গ্যারেজ ব্যবহার করেন?', asked_at: '2026-12-02T10:00:00+06:00' },
        ],
      }),
      'POST /citizen/applications/a1/clarifications/c1/answer/': APP(),
    })
    const form = await screen.findByRole('form', { name: 'কার্যালয়ের একটি প্রশ্ন আছে' })
    expect(form).toHaveTextContent('কোন গ্যারেজ ব্যবহার করেন?')
    const send = screen.getByRole('button', { name: 'উত্তর পাঠান' })
    expect(send).toBeDisabled() // an empty answer cannot be sent
    await userEvent.type(screen.getByLabelText('আপনার উত্তর'), 'জোন ৯ এর গ্যারেজ')
    await userEvent.click(screen.getByRole('button', { name: 'upload-stub' }))
    await userEvent.click(send)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/citizen/applications/a1/clarifications/c1/answer/',
        expect.objectContaining({
          method: 'POST',
          body: { answer: 'জোন ৯ এর গ্যারেজ', file_ids: ['file-1'] },
        }),
      ),
    )
  })

  it('a returned application shows the reason, takes new documents and is resubmitted with a note', async () => {
    open({
      'GET /citizen/applications/a1/': APP({
        state: 'RETURNED',
        can_resubmit: true,
        return_reason: 'এনআইডি কপি অস্পষ্ট',
      }),
      'POST /citizen/applications/a1/documents/': APP({ state: 'RETURNED', can_resubmit: true }),
      'POST /citizen/applications/a1/resubmit/': APP({ state: 'UNDER_DSCC_VERIFICATION' }),
    })
    const panel = await screen.findByRole('region', { name: 'সংশোধনের জন্য ফেরত' })
    expect(panel).toHaveTextContent('এনআইডি কপি অস্পষ্ট')
    await userEvent.selectOptions(screen.getByLabelText('নথির ধরন'), 'PHOTO')
    await userEvent.click(screen.getByRole('button', { name: 'upload-stub' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/citizen/applications/a1/documents/',
        expect.objectContaining({ body: { doc_type: 'PHOTO', file_id: 'file-1' } }),
      ),
    )
    expect(await screen.findByText('১টি নথি যুক্ত হয়েছে')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('কার্যালয়ের জন্য নোট (ঐচ্ছিক)'), 'পরিষ্কার কপি দিলাম')
    await userEvent.click(screen.getByRole('button', { name: 'কার্যালয়ে ফেরত পাঠান' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/citizen/applications/a1/resubmit/',
        expect.objectContaining({ body: { note: 'পরিষ্কার কপি দিলাম' } }),
      ),
    )
  })

  it('shows neither card when there is nothing to answer or fix', async () => {
    open({ 'GET /citizen/applications/a1/': APP() })
    await screen.findByRole('heading', { name: 'APP-2026-000009' })
    expect(screen.queryByRole('form')).toBeNull()
    expect(screen.queryByRole('region', { name: 'সংশোধনের জন্য ফেরত' })).toBeNull()
  })
})

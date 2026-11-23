import { screen, waitFor } from '@testing-library/react'
import { Route, Routes, useLocation } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import QrLandingPage from './pages/QrLandingPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

function Where() {
  return <p data-testid="where">{useLocation().pathname}</p>
}
function page() {
  return renderWithProviders(
    <>
      <Where />
      <Routes>
        <Route path="/q/:token" element={<QrLandingPage />} />
        <Route path="*" element={<i />} />
      </Routes>
    </>,
    { route: '/q/abc' },
  )
}
const err = (status: number) =>
  new ApiError({ status, type: 'x', code: 'x', messageBn: '', messageEn: '' })

function failWith(status: number) {
  mocks.apiFetch.mockImplementation((url?: string) =>
    String(url ?? '').startsWith('/qr/') ? Promise.reject(err(status)) : Promise.resolve({}),
  )
}

beforeEach(() => mocks.apiFetch.mockReset())

describe('QrLandingPage', () => {
  it('sends staff to the vehicle profile it resolves to', async () => {
    mocks.apiFetch.mockResolvedValue({ result: 'OK', path: '/vehicles/v1' })
    page()
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/vehicles/v1'))
    expect(mocks.apiFetch).toHaveBeenCalledWith('/qr/abc/resolve/')
  })

  it('shows a citizen only a neutral note', async () => {
    mocks.apiFetch.mockResolvedValue({ result: 'CITIZEN' })
    page()
    expect(await screen.findByText('স্ক্যান করতে কর্মকর্তা অ্যাপ ব্যবহার করুন')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'আমার নাগরিক পোর্টাল খুলুন' })).toHaveAttribute(
      'href',
      '/citizen/',
    )
  })

  it('says "not found" for an unknown or revoked code', async () => {
    failWith(404)
    page()
    expect(await screen.findByText('কোড পাওয়া যায়নি')).toBeInTheDocument()
  })

  it('says "not allowed" to staff without the permission', async () => {
    failWith(403)
    page()
    expect(await screen.findByText('অনুমতি নেই')).toBeInTheDocument()
  })
})

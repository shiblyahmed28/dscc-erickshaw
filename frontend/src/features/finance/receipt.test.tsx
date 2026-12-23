import { render, screen, waitFor } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { routes } from '@/apps/citizen/routes'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { ThemeProvider } from '@/shared/theme/ThemeProvider'
import { QueryClientProvider } from '@tanstack/react-query'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

const summary = {
  receipt_no: 'RCP-2026-000001',
  issued_on: '2026-12-05',
  amount: '1150.00',
  currency: 'BDT',
  channel: 'BKASH',
  payee: 'ঢাকা দক্ষিণ সিটি কর্পোরেশন',
  invoice_no: 'INV-2026-000001',
  status: 'VALID' as const,
  payer_name_bn: 'রহিম',
  payer_name_en: 'Rahim',
}

/**
 * The page a receipt's QR opens — `{CITIZEN_BASE_URL}/citizen/receipt/<token>` (ADR-X73).
 *
 * The **real** citizen routes are mounted with the **real** basename (`/citizen`), because the
 * basename is what decides the URL the QR opens. A test that mounts the page on its own route
 * passes even when the link in the receipt PDF is dead — that is exactly how the dead link
 * survived: the backend built `{PUBLIC_BASE_URL}/receipt/<token>` while the SPA is served under
 * `/citizen` (frontend/src/apps/citizen/main.tsx).
 */
function renderPage(token = 'tok-123') {
  const router = createMemoryRouter(routes, {
    basename: '/citizen',
    initialEntries: [`/citizen/receipt/${token}`],
  })
  // the providers without a router of their own: the router below is the real one
  const wrapper = ({ children }: { children: React.ReactNode }) => (
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <QueryClientProvider client={createQueryClient()}>{children}</QueryClientProvider>
      </ThemeProvider>
    </I18nextProvider>
  )
  return render(<RouterProvider router={router} />, { wrapper })
}

describe('the public receipt page', () => {
  beforeEach(() => {
    mocks.apiFetch.mockReset()
  })

  it('shows the receipt summary and never asks for a login', async () => {
    mocks.apiFetch.mockResolvedValue(summary)
    renderPage()
    await waitFor(() => expect(screen.getByText('RCP-2026-000001')).toBeInTheDocument())
    expect(mocks.apiFetch).toHaveBeenCalledWith('/public/receipts/tok-123/')
    expect(screen.getByText('INV-2026-000001')).toBeInTheDocument()
    // B-039: the method's name, not its stored code
    expect(screen.getByText(/^(বিকাশ|bKash)$/)).toBeInTheDocument()
    expect(screen.queryByText('BKASH')).toBeNull()
  })

  it('shows a reversed receipt as reversed', async () => {
    mocks.apiFetch.mockResolvedValue({ ...summary, status: 'REVERSED' })
    renderPage()
    await waitFor(() => expect(screen.getByText('RCP-2026-000001')).toBeInTheDocument())
    // the chip carries the state, not a raw "REVERSED" string in the summary list
    expect(screen.getAllByText(/REVERSED|Reversed|বিপরীত/).length).toBeGreaterThan(0)
  })

  it('shows a message and no summary when the token is unknown', async () => {
    mocks.apiFetch.mockRejectedValue(new Error('404'))
    renderPage('bad-token')
    await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument())
    expect(screen.queryByText('RCP-2026-000001')).not.toBeInTheDocument()
  })

  it('is served under the /citizen basename the receipt QR points at', async () => {
    mocks.apiFetch.mockResolvedValue(summary)
    renderPage()
    await waitFor(() => expect(screen.getByText('RCP-2026-000001')).toBeInTheDocument())
    // the page renders inside the citizen app, so the QR's URL finds it (ADR-X73)
    expect(screen.getByText('RCP-2026-000001')).toBeInTheDocument()
  })
})

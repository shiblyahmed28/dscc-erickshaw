import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import SmsOutboxPage from './pages/SmsOutboxPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('SMS outbox page (W2.2)', () => {
  it('explains that the page is only for the mock provider when the API says no', async () => {
    mocks.apiFetch.mockImplementation(async () => {
      throw new ApiError({
        status: 404,
        type: 'not_found',
        code: 'not_found',
        messageBn: 'নেই',
        messageEn: 'Not found',
      })
    })
    renderWithProviders(<SmsOutboxPage />)
    expect(await screen.findByText('এসএমএস আউটবক্স পাওয়া যাচ্ছে না')).toBeInTheDocument()
  })

  it('lists what the test provider sent', async () => {
    mocks.apiFetch.mockResolvedValue({
      results: [
        {
          id: 1,
          to: '+8801712345678',
          sender: 'DSCC',
          text: 'আপনার কোড 123456',
          created_at: '2026-11-26T10:00:00Z',
        },
      ],
    })
    renderWithProviders(<SmsOutboxPage />)
    expect(await screen.findByText('আপনার কোড 123456')).toBeInTheDocument()
    expect(screen.getByText('+8801712345678')).toBeInTheDocument()
  })
})

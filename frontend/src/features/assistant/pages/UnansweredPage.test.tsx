import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import UnansweredPage from './UnansweredPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const REPORT = {
  total: 40,
  unanswered: 10,
  answered_percent: 75,
  questions: [
    { text: 'আজকের আবহাওয়া কেমন', lang: 'bn', count: 4 },
    { text: 'can i fly a drone', lang: 'en', count: 2 },
  ],
  by_intent: { fallback: 10 },
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue(REPORT)
})

describe('UnansweredPage (X10.5)', () => {
  it('lists the unanswered questions with how often they were asked, and the totals', async () => {
    renderWithProviders(<UnansweredPage />)
    const table = await screen.findByRole('table', { name: 'সহকারী: উত্তর না পাওয়া প্রশ্ন' })
    expect(within(table).getByText('আজকের আবহাওয়া কেমন')).toBeInTheDocument()
    expect(within(table).getByText('can i fly a drone')).toBeInTheDocument()
    expect(within(table).getByText('৪')).toBeInTheDocument() // Bangla digits
    expect(screen.getByText('৭৫.০%')).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/assistant/unanswered/')
  })

  it('says so when nothing was missed', async () => {
    mocks.apiFetch.mockResolvedValue({
      ...REPORT,
      total: 0,
      unanswered: 0,
      answered_percent: null,
      questions: [],
    })
    renderWithProviders(<UnansweredPage />)
    expect(await screen.findByText('উত্তর না পাওয়া কোনো প্রশ্ন এখনও নেই।')).toBeInTheDocument()
    expect(screen.getByText('—')).toBeInTheDocument()
  })
})

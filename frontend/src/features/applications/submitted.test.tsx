import { screen } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/applications.json'
import { renderWithProviders } from '@/test/utils'
import { makeDraft } from './fixtures'
import AcknowledgementPage from './pages/AcknowledgementPage'
import { SubmittedPage } from './pages/SubmittedPage'
import { dueOn } from './states'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const app = (type: string) =>
  makeDraft([], {
    type: type as never,
    application_no: 'APP-2026-000123',
    sla_due_on: '2027-02-04',
  })

beforeEach(() => {
  mocks.apiFetch.mockReset()
  window.print = vi.fn()
})

// Rule 4(3): the clock of a registration starts with the registration fee (X11, I-50)
describe('what the counter tells after the submit', () => {
  const show = (type: string, page: 'done' | 'slip') => {
    mocks.apiFetch.mockResolvedValue(app(type))
    renderWithProviders(
      <Routes>
        <Route
          path="/applications/:id"
          element={page === 'done' ? <SubmittedPage /> : <AcknowledgementPage />}
        />
      </Routes>,
      { route: '/applications/a1' },
    )
  }

  it('names the next fee and promises no decision date for a registration', async () => {
    show('NEW', 'done')
    expect(await screen.findByTestId('application-no')).toHaveTextContent('APP-2026-000123')
    expect(screen.getByText(bn.done.dueAfterFee)).toBeInTheDocument()
    expect(screen.getByText(bn.done.nextFee)).toBeInTheDocument()
    expect(screen.queryByText(/২০২৭/)).toBeNull()
  })

  it('prints the same on the slip', async () => {
    show('NEW', 'slip')
    expect(await screen.findByText('APP-2026-000123')).toBeInTheDocument()
    expect(screen.getByText(bn.done.dueAfterFee)).toBeInTheDocument()
    expect(screen.queryByText(/২০২৭/)).toBeNull()
  })

  it('keeps the date of a request that starts its clock at the submit', async () => {
    show('TRANSFER', 'done')
    expect(await screen.findByText(/৪ ফেব্রুয়ারি ২০২৭/)).toBeInTheDocument()
    expect(screen.getByText(bn.done.next)).toBeInTheDocument()
  })
})

it('takes the legal date for the decision once that clock runs', () => {
  expect(dueOn({ sla_due_on: '2027-02-04', legal_due_on: null })).toBe('2027-02-04')
  expect(dueOn({ sla_due_on: '2027-02-04', legal_due_on: '2027-03-01' })).toBe('2027-03-01')
})

it('names no date for the decision once it is made', () => {
  const due = { sla_due_on: '2027-02-04', legal_due_on: null }
  expect(dueOn({ ...due, state: 'UNDER_DSCC_VERIFICATION' })).toBe('2027-02-04')
  expect(dueOn({ ...due, state: 'COLLECTED' })).toBeNull()
})

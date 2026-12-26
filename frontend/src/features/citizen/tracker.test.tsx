import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import citizen from '@/locales/bn/citizen.json'
import { renderWithProviders } from '@/test/utils'
import { Tracker } from './components/Tracker'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

const step = (no: number, code: string, status: string, extra: Record<string, unknown> = {}) => ({
  step_no: no,
  code,
  name_bn: `ধাপ ${code}`,
  name_en: `Step ${code}`,
  stage_kind: 'PAYMENT',
  organisation_kind: 'CITIZEN',
  status,
  progress: { ACTIVE: 'CURRENT', CANCELLED: 'SKIPPED' }[status] ?? status,
  activated_on: '2026-11-26',
  completed_at: status === 'DONE' ? '2026-11-26T10:00:00+06:00' : null,
  ...extra,
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue({
    application_no: 'APP-2026-000001',
    kind: 'NEW_REGISTRATION',
    root_application_no: null,
    state: 'FITNESS_FEE_DUE',
    label: { bn: 'ফিটনেস ফি বাকি', en: 'Fitness fee due' },
    next_action: { bn: 'ফিটনেস ফি পরিশোধ করুন।', en: 'Pay the fitness fee.' },
    next_step: {
      code: 'PAY_FEE',
      title_bn: 'ফি পরিশোধ করুন',
      title_en: 'Pay the fee',
      text_bn: 'ফিটনেস ফি পরিশোধ করুন।',
      text_en: 'Pay the fitness fee.',
      button: { label_bn: 'এখনই পরিশোধ করুন', label_en: 'Pay now', target: '/dues/inv1/pay' },
      due_at: null,
      amount: null,
      appointment: null,
      blocking_party: 'CITIZEN',
    },
    waiting_for: { party: 'CITIZEN', since: null },
    steps: [
      step(1, 'FORM_FEE', 'DONE'),
      step(2, 'SUBMIT', 'DONE'),
      step(3, 'FITNESS_FEE', 'ACTIVE', { invoice_id: 'inv1' }),
      step(4, 'BOOKING', 'PENDING'),
      step(5, 'VERIFICATION', 'SKIPPED'),
    ],
    history: [],
    clock: { formally_received_on: null, legal_due_on: null, days_left: null, sla_days: 30 },
  })
})

describe('Citizen tracker', () => {
  it('shows each step with its state, the current one, the next action and how to pay', async () => {
    renderWithProviders(<Tracker id="a1" />)
    const box = await screen.findByTestId('tracker')
    expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/applications/a1/tracker/')
    expect(screen.getByTestId('next-action')).toHaveTextContent('ফিটনেস ফি পরিশোধ করুন।')
    const items = within(box).getAllByRole('listitem')
    expect(items).toHaveLength(4) // the skipped step is not shown
    expect(items[0]).toHaveTextContent(citizen.tracker.progress.DONE)
    expect(items[2]).toHaveAttribute('aria-current', 'step')
    expect(within(items[2]!).getByRole('link', { name: citizen.tracker.pay })).toHaveAttribute(
      'href',
      '/dues/inv1/pay',
    )
    expect(items[3]).toHaveTextContent(citizen.tracker.progress.PENDING)
    expect(screen.queryByTestId('decision-by')).toBeNull() // the clock has not started
    // X9.4: the next-step box has its button, from the server's answer
    expect(screen.getByTestId('next-step')).toHaveAttribute('data-code', 'PAY_FEE')
    expect(screen.getByRole('link', { name: 'এখনই পরিশোধ করুন' })).toHaveAttribute(
      'href',
      '/dues/inv1/pay',
    )
  })

  it('has a horizontal list on a wide screen and a vertical one on a phone (X9.4)', async () => {
    renderWithProviders(<Tracker id="a1" />)
    const list = await screen.findByTestId('tracker-steps')
    expect(list.className).toContain('md:flex') // desktop: in a row
    expect(list.className).toContain('grid') // phone: one under the other
  })

  it('does not offer a button when the office is the one being waited for', async () => {
    const base = await mocks.apiFetch()
    mocks.apiFetch.mockResolvedValue({
      ...base,
      next_step: { ...base.next_step, code: 'WAIT_DSCC', button: null, blocking_party: 'DSCC' },
    })
    renderWithProviders(<Tracker id="a1" />)
    const box = await screen.findByTestId('next-step')
    expect(box.querySelector('a')).toBeNull()
    // who is waited for is the title; it is not said a second time above it
    expect(box.children).toHaveLength(2)
  })

  it('shows the decision date with the working days from the rule once the clock runs', async () => {
    const base = await mocks.apiFetch()
    mocks.apiFetch.mockResolvedValue({
      ...base,
      clock: {
        formally_received_on: '2026-12-01',
        legal_due_on: '2027-01-13',
        days_left: 20,
        sla_days: 25,
      },
    })
    renderWithProviders(<Tracker id="a1" />)
    const line = await screen.findByTestId('decision-by')
    expect(line).toHaveTextContent('২৫') // the rule's value in Bangla digits, not a fixed 30
  })

  it('names the current status and lists the status history', async () => {
    mocks.apiFetch.mockResolvedValue({
      ...(await mocks.apiFetch('/x')),
      history: [
        {
          state: 'FORM_BOUGHT',
          label: { bn: 'ফরম কেনা হয়েছে', en: 'Form bought' },
          at: '2026-11-26T10:00:00+06:00',
        },
        {
          state: 'FITNESS_FEE_DUE',
          label: { bn: 'ফিটনেস ফি বাকি', en: 'Fitness fee due' },
          at: '2026-11-27T10:00:00+06:00',
        },
      ],
    })
    renderWithProviders(<Tracker id="a1" />)
    expect(await screen.findByTestId('tracker-state')).toHaveTextContent('ফিটনেস ফি বাকি')
    expect(within(screen.getByTestId('tracker-history')).getAllByRole('listitem')).toHaveLength(2)
  })
})

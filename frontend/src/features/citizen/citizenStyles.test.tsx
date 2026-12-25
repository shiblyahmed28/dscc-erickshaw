import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import HomePage from '@/apps/citizen/pages/HomePage'
import { ApiError } from '@/shared/api/errors'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { UiStyleContext } from '@/shared/style/context'
import { FALLBACK_APPEARANCE, type UiStyle } from '@/shared/style/styles'
import { Tracker } from './components/Tracker'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false, isPending: false },
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const STEP = (code: string, no: number, progress: string, extra = {}) => ({
  code,
  step_no: no,
  name_bn: `ধাপ ${no}`,
  name_en: `Step ${no}`,
  progress,
  completed_at: null,
  invoice_id: null,
  ...extra,
})
const NEXT = (code: string, party: string, extra = {}) => ({
  code,
  title_bn: 'ফি পরিশোধ করুন',
  title_en: 'Pay the fee',
  text_bn: 'ফিটনেস ফি দিন',
  text_en: 'Pay the fitness fee',
  blocking_party: party,
  amount: '500.00',
  due_at: '2026-12-20',
  appointment: null,
  button: { target: '/dues/inv1/pay', label_bn: 'পরিশোধ', label_en: 'Pay' },
  ...extra,
})
const TRACKER = (next: unknown) => ({
  label: { bn: 'ফি বাকি', en: 'Fee due' },
  next_step: next,
  clock: { legal_due_on: null, sla_days: 0 },
  steps: [
    STEP('A', 1, 'DONE'),
    STEP('B', 2, 'CURRENT', { invoice_id: 'inv1' }),
    STEP('C', 3, 'PENDING'),
  ],
  history: [],
})

function route(next: unknown) {
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url.includes('/citizen/me/'))
      return Promise.resolve({
        profile_complete: true,
        profile: { name_bn: 'রহিম', name_en: 'Rahim' },
      })
    if (url.includes('/citizen/actions/'))
      return Promise.resolve([{ id: 'a1', application_no: 'APP-1', next_step: next }])
    if (url.includes('/tracker/')) return Promise.resolve(TRACKER(next))
    if (url.includes('/citizen/applications/'))
      return Promise.resolve([{ id: 'a1', application_no: 'APP-1', next_step: next }])
    if (url.includes('/citizen/vehicles/')) return Promise.resolve([{ id: 'v1' }])
    if (url.includes('/citizen/dues/'))
      return Promise.resolve({ summary: { open_count: 1, open_total: '500.00' }, items: [] })
    if (url.includes('/citizen/cases/')) return Promise.resolve([])
    if (url.includes('contact')) return Promise.resolve({ contacts: [] })
    return Promise.resolve([])
  })
}

function inStyle(style: UiStyle, ui: ReactNode) {
  const value = {
    style,
    appearance: FALLBACK_APPEARANCE,
    choice: style,
    choose: () => {},
    adopt: () => {},
  }
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={createQueryClient()}>
        <UiStyleContext.Provider value={value}>
          <MemoryRouter>{ui}</MemoryRouter>
        </UiStyleContext.Provider>
      </QueryClientProvider>
    </I18nextProvider>,
  )
}

beforeEach(async () => {
  mocks.apiFetch.mockReset()
  mocks.me = {
    data: { name_bn: 'রহিম', name_en: 'Rahim', permissions: [], scopes: {}, all_scope_codes: [] },
    isError: false,
    isPending: false,
  }
  await i18n.changeLanguage('bn')
})

it.each(['classic', 'poth', 'nothi'] as const)(
  'an account that cannot be read is an error in %s, not an empty profile (X11, I-63)',
  async (style) => {
    route(NEXT('PAY_FEE', 'CITIZEN'))
    const answer = mocks.apiFetch.getMockImplementation() as (url: string) => Promise<unknown>
    mocks.apiFetch.mockImplementation((url: string) =>
      url.includes('/citizen/me/')
        ? Promise.reject(
            new ApiError({
              status: 403,
              type: 'about:blank',
              code: 'permission_denied',
              messageBn: 'না',
              messageEn: 'no',
            }),
          )
        : answer(url),
    )
    inStyle(style, <HomePage />)
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByText(i18n.t('citizen:home.profileCard'))).toBeNull()
  },
)

it.each(['classic', 'poth', 'nothi'] as const)(
  'names what must be renewed soon in %s, instead of "nothing is waiting"',
  async (style) => {
    route(NEXT('PAY_FEE', 'CITIZEN'))
    const answer = mocks.apiFetch.getMockImplementation() as (url: string) => Promise<unknown>
    const fitness = {
      state: 'EXPIRING',
      valid_until: '2027-01-08',
      days_left: 13,
      legal_to_operate: true,
      renewal_application_id: null,
    }
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url.includes('/citizen/actions/')) return Promise.resolve([])
      if (url.includes('/citizen/vehicles/'))
        return Promise.resolve([
          { id: 'v1', chassis_no: 'CH-1', registration: { fitness } },
          {
            id: 'v2',
            chassis_no: 'CH-2',
            registration: { fitness: { ...fitness, renewal_application_id: 'a9' } },
          },
        ])
      if (url.includes('/citizen/licences/'))
        return Promise.resolve([
          {
            id: 'l1',
            licence_no: 'DL-1',
            status: 'EXPIRED',
            valid_until: '2026-12-01',
            renewal: { can_start: true, application_id: null },
          },
        ])
      return answer(url)
    })
    inStyle(style, <HomePage />)
    const due = await screen.findAllByTestId('renewal-due')
    expect(due).toHaveLength(2) // the one whose renewal runs already is not asked again
    expect(due[0]).toHaveTextContent('CH-1')
    expect(due[0]).toHaveTextContent('৮ জানুয়ারি ২০২৭ তারিখে শেষ হবে')
    expect(due[1]).toHaveTextContent('শেষ হয়েছে')
    expect(screen.queryByText(i18n.t('citizen:home.todoEmpty'))).toBeNull()
    expect(screen.queryByText(i18n.t('citizen:poth.nothingNow'))).toBeNull()
  },
)

describe.each([
  ['poth', 'now-card'],
  ['nothi', 'ticket'],
] as const)('the citizen home in %s', (style, card) => {
  it('shows the next action the server names, with its button, and the journey', async () => {
    route(NEXT('PAY_FEE', 'CITIZEN'))
    const { container } = inStyle(style, <HomePage />)
    const todo = await screen.findByTestId('todo-card')
    expect(todo.getAttribute('data-slot')).toBe(card)
    expect(await within(todo).findByTestId('next-step-title')).toHaveProperty(
      'textContent',
      'ফি পরিশোধ করুন',
    )
    expect(within(todo).getByRole('link', { name: 'পরিশোধ' }).getAttribute('href')).toBe(
      '/dues/inv1/pay',
    )
    expect(within(todo).getByTestId('next-step-due')).toBeTruthy()
    const stops = await screen
      .findAllByRole('listitem')
      .then(() => container.querySelectorAll('[data-slot="journey-stop"]'))
    expect(Array.from(stops).map((s) => s.getAttribute('data-progress'))).toEqual([
      'DONE',
      'CURRENT',
      'PENDING',
    ])
    expect(container.querySelector('[aria-current="step"]')).toBeTruthy()
  })

  it('says so when nothing is waiting', async () => {
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url.includes('/citizen/me/'))
        return Promise.resolve({ profile_complete: true, profile: {} })
      if (url.includes('/citizen/dues/'))
        return Promise.resolve({ summary: { open_count: 0, open_total: '0.00' }, items: [] })
      return Promise.resolve([])
    })
    inStyle(style, <HomePage />)
    const todo = await screen.findByTestId('todo-card')
    expect(todo.textContent).toContain('কিছু অপেক্ষায় নেই')
  })

  it('offers the four applications as links to the chooser', async () => {
    route(NEXT('PAY_FEE', 'CITIZEN'))
    const { container } = inStyle(style, <HomePage />)
    await screen.findByTestId('todo-card')
    const kinds = Array.from(container.querySelectorAll('a[data-kind]')).map((a) => [
      a.getAttribute('data-kind'),
      a.getAttribute('href'),
    ])
    expect(kinds).toEqual([
      ['erickshaw', '/apply?kind=erickshaw'],
      ['driving', '/apply?kind=driving'],
      ['garage', '/apply?kind=garage'],
      ['manufacturer', '/apply?kind=manufacturer'],
    ])
  })

  it('waits for someone else: the same words, no button of the citizen', async () => {
    route(NEXT('IN_REVIEW', 'DSCC', { button: null, amount: null }))
    inStyle(style, <HomePage />)
    const todo = await screen.findByTestId('todo-card')
    expect(await within(todo).findByTestId('next-action')).toBeTruthy()
    expect(within(todo).queryByRole('link', { name: 'পরিশোধ' })).toBeNull()
  })
})

describe.each(['poth', 'nothi'] as const)('the tracker in %s', (style) => {
  it('draws the stages as a journey with the same hooks as classic', async () => {
    route(NEXT('PAY_FEE', 'CITIZEN'))
    const { container } = inStyle(style, <Tracker id="a1" />)
    await screen.findByTestId('tracker-steps')
    expect(container.querySelector('[data-slot="journey"]')?.getAttribute('data-variant')).toBe(
      style,
    )
    expect(screen.getByRole('link', { name: 'এখন পরিশোধ করুন' }).getAttribute('href')).toBe(
      '/dues/inv1/pay',
    )
  })
})

describe('the tracker in classic', () => {
  it('is the list it always was', async () => {
    route(NEXT('PAY_FEE', 'CITIZEN'))
    const { container } = inStyle('classic', <Tracker id="a1" />)
    await screen.findByTestId('tracker-steps')
    expect(container.querySelector('[data-slot="journey"]')).toBeNull()
  })
})

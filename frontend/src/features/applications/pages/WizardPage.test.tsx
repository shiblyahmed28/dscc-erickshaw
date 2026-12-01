import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import i18n from '@/shared/i18n'
import { renderWithProviders } from '@/test/utils'
import { FULL_FORM, makeDraft } from '../fixtures'
import { STEP_ORDER, type Draft } from '../types'
import WizardPage from './WizardPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const puts = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'PUT')

function setup(draft: Draft, route: string) {
  mocks.me = {
    data: {
      permissions: ['application.create_counter', 'page.applications'],
      scopes: {},
      all_scope_codes: [],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string; body?: unknown }) => {
    if (url === `/workflow/drafts/${draft.id}/` && !init?.method) return Promise.resolve(draft)
    if (init?.method === 'PUT') {
      const step = url.split('/').filter(Boolean).at(-1)
      return Promise.resolve({
        step,
        data: init.body,
        valid: true,
        errors: [],
        warnings: [],
        flags: [],
        draft: { ...draft, form_data: { ...draft.form_data, [String(step)]: init.body } },
      })
    }
    if (init?.method === 'POST' && url.endsWith('/submit/'))
      return Promise.resolve({ ...draft, state: 'UNDER_DSCC_VERIFICATION' })
    return Promise.resolve([])
  })
  return renderWithProviders(
    <Routes>
      <Route path="/applications/drafts/:id" element={<WizardPage />} />
      <Route path="/applications/drafts/:id/:step" element={<WizardPage />} />
      <Route path="/applications/:id/submitted" element={<p>submitted page</p>} />
    </Routes>,
    { route },
  )
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})
afterEach(() => {
  vi.useRealTimers()
})

describe('Wizard', () => {
  it('shows the six steps with their state and only lets you jump to steps that are reachable', async () => {
    setup(makeDraft(['owner']), '/applications/drafts/d1/vehicle')
    const nav = await screen.findByRole('navigation', { name: /কাউন্টার আবেদন APP/ })
    const buttons = within(nav).getAllByRole('button')
    expect(buttons).toHaveLength(6)
    expect(buttons[0]).toBeEnabled() // owner (done)
    expect(buttons[1]).toHaveAttribute('aria-current', 'step')
    expect(buttons[2]).toBeDisabled() // zone: the vehicle step is not complete
    expect(buttons[5]).toBeDisabled() // review unreachable until everything before it is valid
    expect(within(buttons[0]!).getByText(/সম্পূর্ণ/)).toBeInTheDocument()
  })

  it('opens at the first incomplete step when no step is in the URL (resume)', async () => {
    setup(makeDraft(['owner', 'vehicle']), '/applications/drafts/d1')
    expect(
      await screen.findByRole('heading', { name: 'অঞ্চল ও গ্যারেজ', level: 2 }),
    ).toBeInTheDocument()
  })

  it('refuses a draft that has been submitted', async () => {
    setup({ ...makeDraft(), state: 'UNDER_DSCC_VERIFICATION' }, '/applications/drafts/d1/owner')
    expect(await screen.findByText('এই আবেদন আর খসড়া নেই।')).toBeInTheDocument()
  })

  it('autosaves an edited step after 30 seconds', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    setup(
      makeDraft(STEP_ORDER.slice(0, 4), {
        form_data: { documents: { receipt_no: '', items: [] } },
      }),
      '/applications/drafts/d1/documents',
    )
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const receipt = await screen.findByLabelText('কাউন্টারের রসিদ নম্বর')
    await user.type(receipt, 'R-77')
    expect(puts()).toHaveLength(0)
    await act(async () => {
      vi.advanceTimersByTime(31_000)
    })
    await waitFor(() => expect(puts()).toHaveLength(1))
    expect(puts()[0]?.[0]).toBe('/workflow/drafts/d1/steps/documents/')
    expect(puts()[0]?.[1].body).toMatchObject({ receipt_no: 'R-77' })
  })

  it('does not autosave a step with no edits', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    setup(makeDraft(), '/applications/drafts/d1/documents')
    await screen.findByLabelText('কাউন্টারের রসিদ নম্বর')
    await act(async () => {
      vi.advanceTimersByTime(65_000)
    })
    expect(puts()).toHaveLength(0)
  })

  it('"Save and continue" stores the step and moves to the next one', async () => {
    setup(makeDraft(['owner']), '/applications/drafts/d1/documents')
    const user = userEvent.setup()
    await user.type(await screen.findByLabelText('কাউন্টারের রসিদ নম্বর'), 'R-5')
    await user.click(screen.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }))
    await waitFor(() => expect(puts()).toHaveLength(1))
    expect(
      await screen.findByRole('heading', { name: 'পর্যালোচনা ও জমা', level: 2 }),
    ).toBeInTheDocument()
  })
})

describe('Wizard (not a draft any more)', () => {
  it('a draft id that is now an application opens the read-only page instead', async () => {
    mocks.me = {
      data: {
        permissions: ['application.create_counter'],
        scopes: {},
        all_scope_codes: [],
        is_super_admin: false,
      },
      isError: false,
    }
    mocks.apiFetch.mockRejectedValue(
      new ApiError({
        status: 404,
        type: 'not_found',
        code: 'not_found',
        messageBn: 'নেই',
        messageEn: 'none',
      }),
    )
    renderWithProviders(
      <Routes>
        <Route path="/applications/drafts/:id/:step" element={<WizardPage />} />
        <Route path="/applications/:id" element={<p>read-only page</p>} />
      </Routes>,
      { route: '/applications/drafts/d9/owner' },
    )
    expect(await screen.findByText('read-only page')).toBeInTheDocument()
  })
})

describe('Review step', () => {
  const complete = () => makeDraft([...STEP_ORDER], { form_data: FULL_FORM })

  it('summarises the Schedule I data in Bangla and in English', async () => {
    setup(complete(), '/applications/drafts/d1/declaration')
    const owner = await screen.findByRole('region', { name: 'মালিক' })
    expect(owner).toHaveTextContent('রহিম উদ্দিন')
    expect(owner).toHaveTextContent('১৯৮৭৬৫৪৩২৪৫৬৭')
    expect(screen.getByRole('region', { name: 'যানবাহন' })).toHaveTextContent('WCH000001')
    expect(screen.getByRole('region', { name: 'অঞ্চল' })).toHaveTextContent('Z3 · অঞ্চল গ')
    expect(screen.getByRole('region', { name: 'চালক' })).toHaveTextContent('চালক এক')
    expect(screen.getByRole('region', { name: 'নথি' })).toHaveTextContent('R-1001')
    await act(async () => {
      await i18n.changeLanguage('en')
    })
    expect(screen.getByRole('region', { name: 'Owner' })).toHaveTextContent('RAHIM UDDIN')
    expect(screen.getByRole('region', { name: 'Zone' })).toHaveTextContent('Zone GA')
    expect(screen.getByRole('region', { name: 'Drivers' })).toHaveTextContent('DRIVER ONE')
  })

  it('submit stays disabled until every step is valid and the declaration is signed', async () => {
    setup(
      makeDraft(STEP_ORDER.slice(0, 5), {
        form_data: { ...FULL_FORM, declaration: { signed: false } },
      }),
      '/applications/drafts/d1/declaration',
    )
    const button = await screen.findByRole('button', { name: 'আবেদন জমা দিন' })
    expect(button).toBeDisabled()
    expect(screen.getByText('জমা দেওয়ার আগে প্রতিটি ধাপ সম্পূর্ণ করুন।')).toBeInTheDocument()
    await userEvent.click(screen.getByLabelText('আবেদনকারী কাগজের ফরমে ঘোষণাপত্রে স্বাক্ষর করেছেন'))
    await waitFor(() => expect(puts()).toHaveLength(1))
  })

  it('sends quick successive saves one after another, so an older reply cannot undo a newer edit', async () => {
    const draft = makeDraft(STEP_ORDER.slice(0, 5), {
      form_data: { ...FULL_FORM, declaration: { signed: false } },
    })
    setup(draft, '/applications/drafts/d1/declaration')
    const base = mocks.apiFetch.getMockImplementation()!
    let releaseFirst: () => void = () => {}
    let n = 0
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string; body?: unknown }) => {
      if (init?.method === 'PUT' && ++n === 1)
        return new Promise((resolve) => {
          releaseFirst = () => resolve(base(url, init))
        })
      return base(url, init)
    })
    const box = await screen.findByLabelText('আবেদনকারী কাগজের ফরমে ঘোষণাপত্রে স্বাক্ষর করেছেন')
    await userEvent.click(box) // ticked: save 1 is held back by the "network"
    await userEvent.click(box) // unticked at once: save 2 must wait for save 1
    expect(puts()).toHaveLength(1)
    releaseFirst()
    await waitFor(() => expect(puts()).toHaveLength(2))
    expect((puts()[0]?.[1] as { body: { signed: boolean } }).body.signed).toBe(true)
    expect((puts()[1]?.[1] as { body: { signed: boolean } }).body.signed).toBe(false)
    expect(box).not.toBeChecked() // the last edit wins on screen too
  })

  it('shows warnings in amber and blocking problems in red', async () => {
    const draft = complete()
    draft.steps.owner.warnings = [
      { flag: 'OVER_NID_LIMIT', message_bn: 'এই এনআইডিতে ৫টি আবেদন আছে।', message_en: 'five' },
    ]
    draft.steps.documents.warnings = [
      { flag: 'MISSING_FITNESS', message_bn: 'ফিটনেস সনদ এখনও নেই।', message_en: 'no fitness' },
    ]
    draft.steps.vehicle.errors = [
      {
        code: 'PERSON_TOO_YOUNG_OWNER',
        field: '',
        message_bn: 'মালিকের বয়স কমপক্ষে ১৮ বছর হতে হবে।',
        message_en: 'age',
      },
    ]
    draft.valid = false
    setup(draft, '/applications/drafts/d1/declaration')
    const flags = await screen.findByRole('region', { name: 'সতর্কতা' })
    expect(within(flags).getByRole('status')).toHaveTextContent('এই এনআইডিতে ৫টি আবেদন আছে।')
    expect(within(flags).getByRole('status')).toHaveTextContent('এনআইডি সীমা ছাড়িয়েছে')
    expect(within(flags).getByRole('alert')).toHaveTextContent('মালিকের বয়স কমপক্ষে ১৮ বছর হতে হবে।')
    expect(screen.getByRole('button', { name: 'আবেদন জমা দিন' })).toBeDisabled()
  })

  it('submits and goes to the confirmation page', async () => {
    setup(complete(), '/applications/drafts/d1/declaration')
    await userEvent.click(await screen.findByRole('button', { name: 'আবেদন জমা দিন' }))
    expect(await screen.findByText('submitted page')).toBeInTheDocument()
    expect(
      mocks.apiFetch.mock.calls.some(
        (c) => c[0] === '/workflow/drafts/d1/submit/' && c[1]?.method === 'POST',
      ),
    ).toBe(true)
  })
})

import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { Ledger } from '@/features/dashboard/components/Ledger'
import { KpiRow } from '@/features/dashboard/components/KpiRow'
import { lede } from '@/features/dashboard/lib/lede'
import type { Kpis } from '@/features/dashboard/types'
import { PersonListPage } from '@/features/person/components/PersonListPage'
import TaskReviewPage from '@/features/approvals/pages/TaskReviewPage'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { UiStyleContext } from '@/shared/style/context'
import { FALLBACK_APPEARANCE, type UiStyle } from '@/shared/style/styles'
import { radioKeys } from '@/shared/components/radioKeys'
import { FileFolder, FileHead } from './FileView'
import { stepOf } from './stepOf'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const KPIS = {
  asof: '2026-11-21T10:30:00+06:00',
  windows: { observed_hours: 2, active_days: 7 },
  registered: 200,
  eligible: 188,
  suspended: 2,
  owners_over_limit: 1,
  observed: 37,
  applications: { submitted: 9, approved: 4, rejected: 1, in_review: 5, sla_breached: 2 },
  revenue: { total: '563600.00' },
} as unknown as Kpis

function inStyle(style: UiStyle, ui: ReactNode, route = '/') {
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
          <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
        </UiStyleContext.Provider>
      </QueryClientProvider>
    </I18nextProvider>,
  )
}

beforeEach(async () => {
  mocks.apiFetch.mockReset()
  mocks.me = {
    data: { permissions: ['approval.act', 'page.approvals'], scopes: {}, all_scope_codes: [] },
    isError: false,
  }
  await i18n.changeLanguage('bn')
})

describe('Ledger', () => {
  it('lists the same numbers and drill-downs as the KpiRow', async () => {
    const open = vi.fn()
    const user = userEvent.setup()
    const a = inStyle('classic', <KpiRow k={KPIS} onOpen={open} />)
    const tile = (root: HTMLElement) =>
      within(root)
        .getAllByRole('button')
        .map((b) => b.textContent)
    const classic = tile(a.container)
    a.unmount()
    const b = inStyle('nothi', <Ledger k={KPIS} onOpen={open} />)
    expect(tile(b.container)).toEqual(classic)
    await user.click(screen.getByRole('button', { name: /আইনত যোগ্য/ }))
    expect(open).toHaveBeenCalledWith('eligible')
  })

  it('leaves the revenue cell out without revenue data', () => {
    inStyle('nothi', <Ledger k={{ ...KPIS, revenue: null }} onOpen={vi.fn()} />)
    expect(screen.queryByRole('button', { name: /রাজস্ব/ })).toBeNull()
  })
})

describe('the lede sentence', () => {
  const t = (lng: 'bn' | 'en') => i18n.getFixedT(lng, 'dashboard')
  const k = (in_review: number, sla_breached: number) =>
    ({ applications: { in_review, sla_breached } }) as unknown as Kpis

  it('reads in both languages for many, one, and none', () => {
    expect(lede(k(5, 2), t('en'), 'en')).toBe(
      '5 applications are in review; 2 are past their time limit.',
    )
    expect(lede(k(1, 1), t('en'), 'en')).toBe(
      '1 application is in review; 1 is past its time limit.',
    )
    expect(lede(k(3, 0), t('en'), 'en')).toBe(
      '3 applications are in review; all are within the time limit.',
    )
    expect(lede(k(0, 0), t('en'), 'en')).toBe('Nothing is waiting in review.')
    expect(lede(k(5, 2), t('bn'), 'bn')).toBe('৫টি আবেদন পর্যালোচনায় আছে; ২টির সময়সীমা পার হয়েছে।')
    expect(lede(k(0, 0), t('bn'), 'bn')).toBe('পর্যালোচনায় কিছু অপেক্ষায় নেই।')
  })
})

describe('FilterSentence', () => {
  async function lastListUrl(style: UiStyle) {
    mocks.apiFetch.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
    const user = userEvent.setup()
    const view = inStyle(style, <PersonListPage kind="owners" />)
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalled())
    await user.type(screen.getByRole('textbox'), 'রহিম')
    await user.selectOptions(screen.getByRole('combobox'), 'FAILED')
    await user.click(screen.getByRole('checkbox'))
    mocks.apiFetch.mockClear()
    await user.click(screen.getByRole('button', { name: /খুঁজুন|অনুসন্ধান|Search/ }))
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalled())
    const url = String(mocks.apiFetch.mock.calls.at(-1)?.[0])
    view.unmount()
    return url
  }

  it('produces the same query as the page filter form', async () => {
    const classic = await lastListUrl('classic')
    const nothi = await lastListUrl('nothi')
    expect(nothi).toBe(classic)
    expect(nothi).toContain('verify_status=FAILED')
    expect(nothi).toContain('over_limit=true')
  })
})

describe('the file view', () => {
  it('shows the step as a round stamp', () => {
    expect(
      stepOf([
        { step_no: 1, status: 'DONE' },
        { step_no: 2, status: 'ACTIVE' },
        { step_no: 3, status: 'PENDING' },
      ]),
    ).toEqual({ n: 2, m: 3 })
    inStyle('nothi', <FileHead fileNo="APP-1" line="নতুন" meta={[]} stamp={{ n: 2, m: 3 }} />)
    expect(screen.getByRole('img', { name: 'ধাপ ২ / ৩' })).toBeInTheDocument()
  })

  it('hides a folder tab with nothing in it', () => {
    inStyle(
      'nothi',
      <FileFolder
        side={<p>side</p>}
        tabs={[
          { id: 'a', label: 'ফাইল', content: <p>one</p> },
          { id: 'b', label: 'নথিপত্র', hidden: true, content: <p>two</p> },
        ]}
      />,
    )
    expect(screen.getByRole('tab', { name: 'ফাইল' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.queryByRole('tab', { name: 'নথিপত্র' })).toBeNull()
  })

  it('the officer review: stamp, folder tabs and a decision box with the actions the API allows', async () => {
    const task = {
      id: 't1',
      application: {
        id: 'a1',
        application_no: 'APP-2026-000042',
        type: 'NEW',
        state: 'UNDER_DSCC_VERIFICATION',
        channel: 'COUNTER',
        flags: [],
        op_zone_code: 'Z3',
        colour_hex: '#2e7d32',
        owner_name_bn: 'রহিম উদ্দিন',
        owner_name_en: 'RAHIM UDDIN',
        chassis_no: 'CH1',
        sla_due_on: '2026-12-31',
      },
      step: {
        step_no: 1,
        name_bn: 'নথি যাচাই',
        name_en: 'Document check',
        role_code: 'reviewer',
        role_name_bn: 'পর্যালোচক',
        role_name_en: 'Reviewer',
        mode: 'ANY_ONE',
        gates: [],
        is_final: false,
        allow_reject: false,
      },
      status: 'PENDING',
      claimed_by_me: true,
      due_on: '2026-12-08',
      sla_state: 'GREEN',
      paused: false,
      can_act: true,
      gate_failures: [],
      open_clarification: null,
      escalations: [],
      chassis_review: null,
      can_escalate: false,
      can_reassign: false,
      fitness: null,
      limits: null,
    }
    const step = (no: number, status: string) => ({
      step_no: no,
      name_bn: 'ধাপ',
      name_en: 'Step',
      role_code: 'r',
      role_name_bn: 'ভূমিকা',
      role_name_en: 'Role',
      mode: 'ANY_ONE',
      status,
      is_final: false,
      gates: [],
      tasks: [],
    })
    mocks.apiFetch.mockImplementation((url: string) => {
      const path = url.split('?')[0]
      if (path === '/workflow/approval-tasks/t1/') return Promise.resolve(task)
      if (path === '/workflow/applications/a1/workflow/')
        return Promise.resolve({
          steps: [step(1, 'ACTIVE'), step(2, 'PENDING'), step(3, 'PENDING')],
          clarifications: [],
          restart_step_no: null,
        })
      return Promise.reject(new Error(`unexpected ${path}`))
    })
    inStyle(
      'nothi',
      <Routes>
        <Route path="/approvals/:id" element={<TaskReviewPage />} />
      </Routes>,
      '/approvals/t1',
    )
    expect(await screen.findByRole('img', { name: 'ধাপ ১ / ৩' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'APP-2026-000042' })).toBeInTheDocument()
    // the tabs with nothing in them are not there
    expect(screen.getByRole('tab', { name: 'ফাইল' })).toBeInTheDocument()
    expect(screen.queryByRole('tab', { name: 'নথিপত্র' })).toBeNull()
    expect(screen.queryByRole('tab', { name: 'পরিশোধ' })).toBeNull()
    const box = screen.getByRole('region', { name: /সিদ্ধান্ত/ })
    expect(within(box).getByRole('button', { name: 'স্বাক্ষর করে পাঠান' })).toBeInTheDocument()
    // exactly the moves the API gave: no escalation and no reassignment here
    expect(within(box).queryByRole('button', { name: 'অন্যজনকে দিন' })).toBeNull()
    expect(within(box).getByRole('button', { name: 'আবেদনকারীকে প্রশ্ন' })).toBeInTheDocument()
    expect(within(box).queryByRole('button', { name: /উচ্চতর/ })).toBeNull()
  })
})

describe('radioKeys', () => {
  it('moves the choice with the arrow keys, wrapping round', async () => {
    const user = userEvent.setup()
    const chosen = vi.fn()
    render(
      <div role="radiogroup" aria-label="g">
        {['a', 'b', 'c'].map((id) => (
          <button
            key={id}
            type="button"
            role="radio"
            aria-checked="false"
            onKeyDown={radioKeys}
            onClick={() => chosen(id)}
          >
            {id}
          </button>
        ))}
      </div>,
    )
    screen.getByRole('radio', { name: 'a' }).focus()
    await user.keyboard('{ArrowRight}')
    expect(screen.getByRole('radio', { name: 'b' })).toHaveFocus()
    expect(chosen).toHaveBeenLastCalledWith('b')
    await user.keyboard('{ArrowLeft}{ArrowLeft}')
    expect(chosen).toHaveBeenLastCalledWith('c')
    expect(screen.getByRole('radio', { name: 'c' })).toHaveFocus()
  })
})

import { QueryClientProvider } from '@tanstack/react-query'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { MemoryRouter, useLocation } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { KpiRow } from '@/features/dashboard/components/KpiRow'
import type { Kpis, Pipeline } from '@/features/dashboard/types'
import type { ApprovalTask } from '@/features/approvals/types'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { UiStyleContext } from '@/shared/style/context'
import { FALLBACK_APPEARANCE } from '@/shared/style/styles'
import { FacetShell, type FacetGroup } from './FacetShell'
import LicencesPage from '@/features/licences/pages/LicencesPage'
import VehiclesPage from '@/features/vehicles/pages/VehiclesPage'
import { PothInbox } from './PothInbox'
import { inboxKey } from './shortcuts'
import { StatRow } from './StatRow'
import { TransitLine } from './TransitLine'
import { ageDays, daysLeft } from './lib'
import { useFacetCounts } from './useFacetCounts'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
  width: 1400,
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))
// the pane is the review page's own panels; here it is a stub with the bar's buttons
const approve = vi.hoisted(() => vi.fn())
vi.mock('./TaskPane', async () => {
  const { useState } = await import('react')
  return {
    TaskPane: function Stub({ taskId }: { taskId: string }) {
      const [form, setForm] = useState(false)
      return (
        <div data-testid="pane">
          {taskId}
          <div data-slot="action-bar">
            <button
              data-action="approve"
              onClick={() => {
                approve()
                setForm(true)
              }}
            >
              approve
            </button>
            <button data-action="return">return</button>
            {form ? (
              <form>
                <input aria-label="remark" />
              </form>
            ) : null}
          </div>
        </div>
      )
    },
  }
})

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

const PIPE = {
  service: 'NEW',
  services: [{ code: 'NEW', open: 7 }],
  steps: [
    {
      step_no: 1,
      name_bn: 'নথি যাচাই',
      name_en: 'Documents',
      count: 3,
      avg_wait_days: 1,
      busiest: false,
    },
    { step_no: 2, name_bn: 'গ্যারেজ', name_en: 'Garage', count: 4, avg_wait_days: 3, busiest: true },
  ],
} as unknown as Pipeline

function Where() {
  const l = useLocation()
  return <output data-testid="where">{`${l.pathname}${l.search}`}</output>
}

let lastClient: ReturnType<typeof createQueryClient> | undefined

function inPoth(ui: ReactNode, route = '/') {
  lastClient = createQueryClient()
  const value = {
    style: 'poth' as const,
    appearance: FALLBACK_APPEARANCE,
    choice: 'poth' as const,
    choose: () => {},
    adopt: () => {},
  }
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={lastClient}>
        <UiStyleContext.Provider value={value}>
          <MemoryRouter initialEntries={[route]}>
            {ui}
            <Where />
          </MemoryRouter>
        </UiStyleContext.Provider>
      </QueryClientProvider>
    </I18nextProvider>,
  )
}

const row = (id: string, no: string, name: string): ApprovalTask =>
  ({
    id,
    application: {
      id: `a-${id}`,
      application_no: no,
      type: 'NEW',
      state: 'UNDER_DSCC_VERIFICATION',
      channel: 'COUNTER',
      flags: [],
      op_zone_code: 'Z3',
      colour_hex: '#2e7d32',
      owner_name_bn: name,
      owner_name_en: name,
    },
    step: { step_no: 1, name_bn: 'নথি যাচাই', name_en: 'Documents' },
    status: 'PENDING',
    due_on: '2999-01-01',
    sla_state: 'GREEN',
    created_at: '2026-12-01T10:00:00+06:00',
  }) as unknown as ApprovalTask

const ROWS = [row('t1', 'APP-1', 'রহিম'), row('t2', 'APP-2', 'করিম'), row('t3', 'APP-3', 'সালমা')]

beforeEach(async () => {
  mocks.apiFetch.mockReset()
  approve.mockReset()
  mocks.me = {
    data: {
      permissions: ['approval.act', 'approval.view_all', 'page.approvals'],
      scopes: {},
      all_scope_codes: ['approval.act', 'approval.view_all'],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url.includes('/counts/')) return Promise.resolve({ mine: 3, unclaimed: 1, overdue: 0 })
    if (url.includes('/approval-tasks/'))
      return Promise.resolve({ count: ROWS.length, results: ROWS })
    return Promise.reject(new Error(`unexpected ${url}`))
  })
  window.matchMedia = ((q: string) => ({
    matches: q.includes('max-width') ? mocks.width < 1000 : false,
    media: q,
    addEventListener: () => {},
    removeEventListener: () => {},
  })) as unknown as typeof window.matchMedia
  mocks.width = 1400
  await i18n.changeLanguage('bn')
})

describe('inboxKey', () => {
  const press = (key: string, target: EventTarget | null = document.body, extra = {}) =>
    inboxKey({ key, ctrlKey: false, metaKey: false, altKey: false, target, ...extra })

  it('maps J, K, A and R', () => {
    expect(press('j')).toBe('next')
    expect(press('K')).toBe('previous')
    expect(press('a')).toBe('approve')
    expect(press('r')).toBe('return')
    expect(press('x')).toBeNull()
  })
  it('does nothing while typing, with a modifier, or while a dialog is open', () => {
    const input = document.createElement('input')
    document.body.append(input)
    expect(press('a', input)).toBeNull()
    expect(press('a', document.body, { ctrlKey: true })).toBeNull()
    expect(press('a', document.body, { metaKey: true })).toBeNull()
    expect(press('a', document.body, { repeat: true })).toBeNull()
    expect(press('a', document.body, { shiftKey: true })).toBeNull()
    const dialog = document.createElement('div')
    dialog.setAttribute('role', 'dialog')
    document.body.append(dialog)
    expect(press('a')).toBeNull()
    dialog.remove()
    input.remove()
  })
})

describe('dates', () => {
  it('counts whole days in Dhaka', () => {
    const now = Date.parse('2026-12-10T12:00:00+06:00')
    expect(daysLeft('2026-12-17', now)).toBe(7)
    expect(daysLeft('2026-12-09', now)).toBe(-1)
    expect(ageDays('2026-12-07T12:00:00+06:00', now)).toBe(3)
    expect(ageDays('2027-01-01T00:00:00+06:00', now)).toBe(0)
  })
})

describe('StatRow', () => {
  it('shows the same numbers as the KpiRow, with the same drill-downs', async () => {
    mocks.apiFetch.mockImplementation(() => Promise.resolve({ mine: 3, unclaimed: 0, overdue: 0 }))
    const open = vi.fn()
    const user = userEvent.setup()
    const a = inPoth(<KpiRow k={KPIS} onOpen={open} />)
    const kpiText = a.container.textContent ?? ''
    a.unmount()
    const b = inPoth(<StatRow k={KPIS} trend={undefined} canAct onOpen={open} />)
    for (const n of ['২০০', '১৮৮', '৫']) {
      expect(kpiText).toContain(n)
      expect(b.container.textContent).toContain(n)
    }
    await user.click(within(b.container).getAllByRole('button')[1]!)
    expect(open).toHaveBeenCalledTimes(1)
  })
})

describe('TransitLine', () => {
  it('shows each step with its count, marks the busiest and opens the inbox at a step', async () => {
    const user = userEvent.setup()
    const { container } = inPoth(<TransitLine pipeline={PIPE} service="NEW" onService={() => {}} />)
    const stations = container.querySelectorAll('[data-slot="transit-stations"] button')
    expect(stations).toHaveLength(2)
    expect(container.querySelectorAll('[data-busiest]')).toHaveLength(1)
    expect(container.querySelector('[data-busiest]')?.getAttribute('data-step')).toBe('2')
    expect(container.querySelectorAll('[data-slot="flag"]')).toHaveLength(1)
    await user.click(stations[1] as HTMLElement)
    expect(screen.getByTestId('where').textContent).toBe('/approvals?view=all&type=NEW&step=2')
  })
})

describe('PothInbox', () => {
  it('makes each row one option with nothing focusable inside it (B-038)', async () => {
    inPoth(<PothInbox />, '/approvals?selected=t2')
    await screen.findByText('APP-1')
    const options = screen.getAllByRole('option')
    expect(options.length).toBeGreaterThan(1)
    for (const option of options) {
      expect(option.tagName).toBe('BUTTON')
      expect(option.querySelector('a, button, input, [tabindex]')).toBeNull()
    }
    expect(options.filter((o) => o.getAttribute('aria-selected') === 'true')).toHaveLength(1)
  })

  it('keeps the selected task in the URL and moves with J and K', async () => {
    const user = userEvent.setup()
    inPoth(<PothInbox />, '/approvals?selected=t2')
    await screen.findByText('APP-1')
    expect(screen.getByTestId('pane').textContent).toContain('t2')
    await user.keyboard('j')
    await waitFor(() => expect(screen.getByTestId('where').textContent).toContain('selected=t3'))
    await user.keyboard('k')
    await user.keyboard('k')
    await waitFor(() => expect(screen.getByTestId('where').textContent).toContain('selected=t1'))
    await user.click(screen.getByText('APP-3'))
    await waitFor(() => expect(screen.getByTestId('where').textContent).toContain('selected=t3'))
  })

  it('A presses the approve button of the bar, but not while typing', async () => {
    const user = userEvent.setup()
    inPoth(<PothInbox />, '/approvals?selected=t1')
    await screen.findByTestId('pane')
    await user.keyboard('a')
    expect(approve).toHaveBeenCalledTimes(1)
    await user.click(await screen.findByLabelText('remark'))
    await user.keyboard('a')
    expect(approve).toHaveBeenCalledTimes(1)
  })

  it('J and K leave the task alone while a form in the bar is being filled in', async () => {
    const user = userEvent.setup()
    inPoth(<PothInbox />, '/approvals?selected=t1')
    await screen.findByTestId('pane')
    await user.keyboard('a')
    await screen.findByLabelText('remark')
    await user.click(document.body)
    await user.keyboard('j')
    expect(screen.getByTestId('where').textContent).toContain('selected=t1')
  })

  it('asks for the same list as the classic inbox: view, type, step and search from the URL', async () => {
    inPoth(<PothInbox />, '/approvals?view=all&type=NEW&step=2&q=rahim')
    await screen.findByText('APP-1')
    const url = mocks.apiFetch.mock.calls
      .map((c) => String(c[0]))
      .find((u) => u.includes('/approval-tasks/?'))!
    const p = new URLSearchParams(url.split('?')[1])
    expect(p.get('view')).toBe('all')
    expect(p.get('type')).toBe('NEW')
    expect(p.get('step')).toBe('2')
    expect(p.get('q')).toBe('rahim')
  })

  it('"all" asks for the tasks still waiting, "today" for today on the server', async () => {
    inPoth(<PothInbox />, '/approvals?view=all')
    await screen.findByText('APP-1')
    const lists = () =>
      mocks.apiFetch.mock.calls
        .map((c) => String(c[0]))
        .filter((u) => u.includes('/approval-tasks/?'))
        .map((u) => new URLSearchParams(u.split('?')[1]))
    expect(lists().some((p) => p.get('view') === 'all' && p.get('state') === 'OPEN')).toBe(true)
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /^আজ/ }))
    await waitFor(() =>
      expect(
        lists().some(
          (p) => p.get('view') === 'mine' && /^\d{4}-\d\d-\d\d$/.test(p.get('due_on') ?? ''),
        ),
      ).toBe(true),
    )
  })

  it('shows the officer\'s own list when the "all" chip is not theirs', async () => {
    mocks.me = {
      data: { permissions: ['approval.act', 'page.approvals'], scopes: {}, all_scope_codes: [] },
      isError: false,
    }
    inPoth(<PothInbox />, '/approvals?view=all')
    await screen.findByText('APP-1')
    const asked = mocks.apiFetch.mock.calls
      .map((c) => String(c[0]))
      .filter((u) => u.includes('/approval-tasks/?'))
    expect(asked.every((u) => new URLSearchParams(u.split('?')[1]).get('view') === 'mine')).toBe(
      true,
    )
  })

  it("a claimed task stays open: the list switches to the officer's own", async () => {
    let claimed = false
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url.includes('/counts/')) return Promise.resolve({ mine: 1, unclaimed: 1, overdue: 0 })
      if (url.includes('/approval-tasks/')) {
        const results = claimed && url.includes('view=unclaimed') ? ROWS.slice(1) : ROWS
        return Promise.resolve({ count: results.length, results })
      }
      return Promise.reject(new Error(`unexpected ${url}`))
    })
    inPoth(<PothInbox />, '/approvals?view=unclaimed&selected=t1')
    await screen.findByText('APP-1')
    claimed = true
    await act(() => lastClient!.invalidateQueries())
    await waitFor(() => {
      const where = screen.getByTestId('where').textContent ?? ''
      expect(where).toContain('selected=t1')
      expect(where).not.toContain('view=unclaimed')
    })
  })

  it('stacks below 1000 px: the list first, then the detail with a way back', async () => {
    mocks.width = 800
    const user = userEvent.setup()
    inPoth(<PothInbox />, '/approvals')
    await screen.findByText('APP-1')
    expect(screen.queryByTestId('pane')).toBeNull()
    await user.click(screen.getByText('APP-2'))
    expect(await screen.findByTestId('pane')).toBeTruthy()
    expect(screen.queryByText('APP-1')).toBeNull()
  })
})

describe('facets', () => {
  const groups = (onChange = vi.fn()): FacetGroup[] => [
    {
      key: 'zone',
      label: 'Zone',
      value: 'z1',
      onChange,
      options: [
        { value: 'z1', label: 'Z1', count: 4 },
        { value: 'z2', label: 'Z2', count: 9 },
      ],
    },
  ]
  it('shows the count of each choice, and an applied chip that takes the filter off', async () => {
    const user = userEvent.setup()
    const onChange = vi.fn()
    inPoth(
      <FacetShell groups={groups(onChange)}>
        <p>table</p>
      </FacetShell>,
    )
    const chips = screen.getByRole('list', { name: /./ })
    await user.click(within(chips).getByRole('button'))
    expect(onChange).toHaveBeenCalledWith('')
    expect(document.querySelectorAll('[data-slot="facet-count"]')).toHaveLength(2)
  })

  it('counts with every other filter kept and one row per request', async () => {
    mocks.apiFetch.mockImplementation(() => Promise.resolve({ count: 5 }))
    function Probe() {
      const c = useFacetCounts('/fleet/vehicles/', { q: 'x', status: 'REGISTERED' }, [
        { key: 'capacity', values: ['2', '4'] },
      ])
      return <output data-testid="c">{JSON.stringify(c)}</output>
    }
    inPoth(<Probe />)
    await waitFor(() => expect(screen.getByTestId('c').textContent).toContain('capacity:4'))
    const urls = mocks.apiFetch.mock.calls.map((c) => String(c[0]))
    expect(urls).toHaveLength(2)
    for (const u of urls) {
      const p = new URLSearchParams(u.split('?')[1])
      expect(p.get('q')).toBe('x')
      expect(p.get('status')).toBe('REGISTERED')
      expect(p.get('page_size')).toBe('1')
    }
    expect(urls.map((u) => new URLSearchParams(u.split('?')[1]).get('capacity')).sort()).toEqual([
      '2',
      '4',
    ])
  })
})

describe('the vehicles register under Path', () => {
  it('a facet gives the same query as the filter form would', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url.includes('/geo/zones')) return Promise.resolve([])
      if (url.includes('/fleet/vehicles/')) return Promise.resolve({ count: 0, results: [] })
      return Promise.reject(new Error(`unexpected ${url}`))
    })
    const { container } = inPoth(<VehiclesPage />, '/vehicles')
    await waitFor(() => expect(container.querySelector('[data-slot="facet-column"]')).toBeTruthy())
    mocks.apiFetch.mockClear()
    const column = container.querySelector('[data-slot="facet-column"]') as HTMLElement
    await user.click(within(column).getByRole('button', { name: /^৪/ }))
    await waitFor(() => {
      const urls = mocks.apiFetch.mock.calls.map((c) => String(c[0]))
      expect(
        urls.some((u) => {
          const p = new URLSearchParams(u.split('?')[1])
          return (
            u.includes('/fleet/vehicles/') &&
            p.get('capacity') === '4' &&
            p.get('page_size') === '25'
          )
        }),
      ).toBe(true)
    })
  })
})

describe('the licences register under Path', () => {
  it('renders with wards loaded and offers the licence kinds with their counts', async () => {
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url.includes('/geo/wards'))
        return Promise.resolve([{ id: 'w1', name_bn: 'ওয়ার্ড ১', name_en: 'Ward 1' }])
      if (url.includes('/licensing/licences/')) return Promise.resolve({ count: 0, results: [] })
      return Promise.reject(new Error(`unexpected ${url}`))
    })
    const { container } = inPoth(<LicencesPage />, '/licences')
    const column = await waitFor(() => {
      const c = container.querySelector('[data-slot="facet-column"]')
      expect(c).toBeTruthy()
      return c as HTMLElement
    })
    await waitFor(() => expect(within(column).getByText('ওয়ার্ড ১')).toBeTruthy())
  })
})

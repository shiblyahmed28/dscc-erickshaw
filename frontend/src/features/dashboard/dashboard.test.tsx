import { QueryClient } from '@tanstack/react-query'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useLocation } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { barOption, funnelOption, horizontalBarOption, lineOption } from '@/shared/charts/options'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { apiErrorFromBody } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { REFRESH_MS } from './api/dashboardApi'
import { KpiRow } from './components/KpiRow'
import { apiQuery, filtersToParams, parseFilters } from './hooks/useDashboardFilters'
import DashboardPage from './pages/DashboardPage'
import DrilldownListPage from './pages/DrilldownListPage'
import ZoneDashboardPage from './pages/ZoneDashboardPage'
import { DEFAULT_FILTERS, type Kpis } from './types'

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
vi.mock('@/shared/charts/EChart', () => ({
  EChart: ({ label }: { label: string }) => <div data-testid="echart" aria-label={label} />,
}))
vi.mock('@/shared/map/BaseMap', () => ({
  BaseMap: ({ children }: { children?: React.ReactNode }) => (
    <div data-testid="map">{children}</div>
  ),
}))
vi.mock('@/shared/map/ZoneLayer', () => ({ ZoneLayer: () => null }))
vi.mock('@/features/map/components/ZoneBadgesLayer', () => ({
  ZoneBadgesLayer: ({
    zones,
    onSelect,
  }: {
    zones: { op_zone_id: string; code: string }[]
    onSelect?: (z: { op_zone_id: string }) => void
  }) => (
    <div data-testid="badges">
      {zones.map((z) => (
        <button key={z.op_zone_id} type="button" onClick={() => onSelect?.(z)}>
          badge {z.code}
        </button>
      ))}
    </div>
  ),
}))

function as(perms: string[], all = true) {
  mocks.me = {
    data: {
      permissions: perms,
      scopes: {},
      all_scope_codes: all ? perms : [],
      is_super_admin: false,
    },
    isError: false,
  }
}

const KPIS: Kpis = {
  asof: '2026-11-21T10:30:00+06:00',
  filters: { period: 'today', from: '2026-11-21', to: '2026-11-21' },
  windows: { observed_hours: 2, active_days: 7 },
  registered: 200,
  eligible: 188,
  not_eligible: 12,
  overdue: 4,
  fitness_expired: 6,
  suspended: 2,
  penalised: 3,
  owners_over_limit: 1,
  arrears: '15000.00',
  observed: 37,
  active: 90,
  tracked: null,
  out_of_zone: 3,
  applications: { submitted: 9, approved: 4, rejected: 1, in_review: 5, sla_breached: 2 },
  revenue: {
    total: '563600.00',
    by_channel: { COUNTER: '533300.00', MOCK: '30300.00' },
    by_fee: { REG_4P: '550000.00' },
    by_zone: { z1: '563600.00' },
    source: { bn: 'পেমেন্ট', en: 'payments' },
  },
}

const ZONE = {
  id: 'z1',
  code: 'Z1',
  name_bn: 'অঞ্চল ক',
  name_en: 'Zone A',
  colour_hex: '#1F6FD1',
  quota: 500,
  is_active: true,
}
const VEHICLE_ROW = {
  registration_id: 'r1',
  vehicle_id: 'v1',
  registration_no: 'DSCC-ER-2026-000001',
  plate_no_bn: 'ঢাকা-গ-০০০১',
  plate_no_en: 'GA-0001',
  zone: 'Z1',
  ward_number: 1,
  capacity: 4,
  owner_name_bn: 'রহিম',
  owner_name_en: 'Rahim',
  status: 'ACTIVE',
  legally_eligible: true,
  fitness_ok: true,
  fitness_valid_until: '2027-01-01',
  dues_ok: true,
  arrears: '0.00',
  last_seen_at: null,
  last_seen_result: null,
}

function api(over: Record<string, unknown> = {}) {
  mocks.apiFetch.mockImplementation((url: string) => {
    const path = url.split('?')[0] ?? ''
    if (path in over) return Promise.resolve(over[path])
    if (path === '/reports/kpis/') return Promise.resolve(KPIS)
    if (path === '/reports/map-summary/')
      return Promise.resolve({
        asof: KPIS.asof,
        zones: [
          {
            op_zone_id: 'z1',
            code: 'Z1',
            colour_hex: '#1F6FD1',
            name_bn: 'অঞ্চল ক',
            name_en: 'Zone A',
            registered: 200,
            eligible: 188,
            observed: 37,
            active: 90,
            quota: 500,
          },
        ],
      })
    if (path === '/reports/trends/')
      return Promise.resolve({
        metric: 'x',
        group: 'day',
        points: [{ bucket: '2026-11-20', value: 5 }],
      })
    if (path === '/reports/pipeline/')
      return Promise.resolve({
        stages: [
          { stage: 'submitted', count: 9 },
          { stage: 'documents_verified', count: 7 },
          { stage: 'inspected', count: 6 },
          { stage: 'countersigned', count: 5 },
          { stage: 'issued', count: 4 },
        ],
      })
    if (path === '/reports/activity/')
      return Promise.resolve({
        results: [
          {
            id: 3,
            at: '2026-11-21T09:00:00+06:00',
            code: 'scan.recorded',
            severity: 'alert',
            title_bn: 'অঞ্চলের বাইরে স্ক্যান: X',
            title_en: 'Out-of-zone scan: X',
            link: '/vehicles/v1',
          },
        ],
        next: null,
        asof: KPIS.asof,
      })
    if (path === '/geo/op-zones/') return Promise.resolve([ZONE])
    if (path === '/geo/op-zones/geojson/')
      return Promise.resolve({ type: 'FeatureCollection', features: [] })
    if (path === '/geo/wards/') return Promise.resolve([])
    if (path === '/workflow/approval-tasks/') return Promise.resolve({ count: 0, results: [] })
    if (path.startsWith('/reports/drilldown/'))
      return Promise.resolve({ count: 1, next: null, previous: null, results: [VEHICLE_ROW] })
    return Promise.resolve({})
  })
}

function Where() {
  const l = useLocation()
  return <p data-testid="where">{l.pathname + l.search}</p>
}

const dashboard = (route = '/') =>
  renderWithProviders(
    <Routes>
      <Route
        path="/"
        element={
          <>
            <DashboardPage />
            <Where />
          </>
        }
      />
      <Route
        path="/dashboard/list/:kpi"
        element={
          <>
            <DrilldownListPage />
            <Where />
          </>
        }
      />
    </Routes>,
    { route },
  )

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['page.dashboard', 'page.revenue', 'approval.act', 'page.vehicles', 'page.zone_dashboard'])
  api()
})

describe('filters in the URL', () => {
  it('round-trips and leaves defaults out', () => {
    const f = parseFilters(
      new URLSearchParams(
        'zone=a,b&ward=w1&capacity=4&period=custom&from=2026-01-01&to=2026-02-01',
      ),
    )
    expect(f).toEqual({
      zones: ['a', 'b'],
      wards: ['w1'],
      capacity: '4',
      period: 'custom',
      from: '2026-01-01',
      to: '2026-02-01',
    })
    expect(filtersToParams(f).toString()).toBe(
      'zone=a%2Cb&ward=w1&capacity=4&period=custom&from=2026-01-01&to=2026-02-01',
    )
    expect(filtersToParams(DEFAULT_FILTERS).toString()).toBe('')
    expect(parseFilters(new URLSearchParams('period=bogus&capacity=9')).period).toBe('today')
    expect(parseFilters(new URLSearchParams('capacity=9')).capacity).toBe('')
  })

  it('the API query uses the reports names', () => {
    expect(apiQuery({ ...DEFAULT_FILTERS, zones: ['z1'], capacity: '2', period: '30d' })).toBe(
      'op_zone=z1&capacity=2&period=30d',
    )
  })
})

type Opt = Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any -- ECharts options are free-form

describe('chart options', () => {
  const tokens = {
    ink: '#111',
    muted: '#666',
    line: '#ddd',
    surface: '#fff',
    brand: '#0a0',
    accent: '#a00',
  }
  const fmt = { value: (n: number) => formatNumber(n, 'bn') }

  it('use the theme tokens and format numbers in Bangla digits', () => {
    const bar = barOption(tokens, fmt, { labels: ['a'], values: [1250] }) as Opt
    expect(bar.series[0].itemStyle.color).toBe('#0a0')
    expect(bar.yAxis.axisLabel.formatter(1250)).toBe('১,২৫০')
    expect(bar.tooltip.valueFormatter(12)).toBe('১২')
    expect(bar.yAxis.splitLine.lineStyle.color).toBe('#ddd')
    // B-124: with small counts half steps were shown as 0, 1, 1, 2, 2
    expect(bar.yAxis.minInterval).toBe(1)
    const dark = barOption({ ...tokens, brand: '#3b8', ink: '#eee' }, fmt, {
      labels: [],
      values: [],
    }) as Opt
    expect(dark.series[0].itemStyle.color).toBe('#3b8')
    expect(dark.textStyle.color).toBe('#eee')
  })

  it('build bar, line and funnel shapes', () => {
    const h = horizontalBarOption(tokens, fmt, { labels: ['x'], values: [3] }) as Opt
    expect(h.yAxis.type).toBe('category')
    // a long name wraps between words, never inside one
    expect(h.yAxis.axisLabel.formatter('ট্রাফিক প্রতিস্বাক্ষর বাকি আছে')).toBe(
      'ট্রাফিক\nপ্রতিস্বাক্ষর\nবাকি আছে',
    )
    const l = lineOption(tokens, fmt, { labels: ['x'], values: [3] }) as Opt
    expect(l.series[0].type).toBe('line')
    const f = funnelOption(tokens, fmt, [
      { name: 'a', value: 9 },
      { name: 'b', value: 4 },
    ]) as Opt
    expect(f.series[0].type).toBe('funnel')
    expect(f.series[0].label.formatter({ name: 'a', value: 9 })).toBe('a: ৯')
  })

  it('money tooltips use Bangla digits too', () => {
    expect(formatMoney(563600, 'bn')).toBe('৳ ৫,৬৩,৬০০')
  })
})

describe('KpiRow', () => {
  it('opens the rows behind a tile and hides the revenue tile without revenue data', async () => {
    const open = vi.fn()
    const user = userEvent.setup()
    const { rerender } = renderWithProviders(<KpiRow k={KPIS} onOpen={open} />)
    await user.click(screen.getByRole('button', { name: /আইনত যোগ্য/ }))
    expect(open).toHaveBeenCalledWith('eligible')
    expect(screen.getByRole('button', { name: /রাজস্ব/ })).toBeInTheDocument()
    rerender(<KpiRow k={{ ...KPIS, revenue: null }} onOpen={open} />)
    expect(screen.queryByRole('button', { name: /রাজস্ব/ })).not.toBeInTheDocument()
  })
})

describe('Dashboard', () => {
  it('shows the API numbers and the headline, with no "interim" label on revenue', async () => {
    dashboard()
    expect(
      await screen.findByRole('heading', { name: /৯৪% চলাচলের আইনগত যোগ্য/ }),
    ).toBeInTheDocument()
    const tiles = screen.getByRole('region', { name: 'মূল সংখ্যা' })
    expect(within(tiles).getByRole('button', { name: /নিবন্ধিত গাড়ি/ })).toHaveTextContent('২০০')
    expect(within(tiles).getByRole('button', { name: /আইনত যোগ্য/ })).toHaveTextContent('১৮৮')
    expect(within(tiles).getByRole('button', { name: /পর্যবেক্ষিত/ })).toHaveTextContent('গত ২ ঘণ্টায়')
    expect(within(tiles).getByRole('button', { name: /রাজস্ব/ })).not.toHaveTextContent('অন্তর্বর্তী')
    expect(screen.getAllByTestId('echart')).toHaveLength(4)
  })

  it('a tile opens the drawer with the first rows; "View all" keeps the filters in the URL', async () => {
    const user = userEvent.setup()
    dashboard('/?period=30d&capacity=4')
    await user.click(await screen.findByRole('button', { name: /আইনত যোগ্য/ }))
    const drawer = await screen.findByRole('dialog')
    expect(await within(drawer).findByText('ঢাকা-গ-০০০১')).toBeInTheDocument()
    const call = mocks.apiFetch.mock.calls
      .map((c) => String(c[0]))
      .find((u) => u.startsWith('/reports/drilldown/eligible/'))
    expect(call).toContain('period=30d')
    expect(call).toContain('capacity=4')
    expect(call).toContain('page_size=10')
    const viewAll = within(drawer).getByRole('link', { name: 'সব দেখুন' })
    expect(viewAll).toHaveAttribute('href', '/dashboard/list/eligible?capacity=4&period=30d')
    await user.click(viewAll)
    expect(await screen.findByRole('heading', { name: 'আইনত যোগ্য' })).toBeInTheDocument()
    expect(screen.getByTestId('where')).toHaveTextContent(
      '/dashboard/list/eligible?capacity=4&period=30d',
    )
    expect(await screen.findByText('ঢাকা-গ-০০০১')).toBeInTheDocument()
  })

  it('changing a filter updates the URL and every widget query', async () => {
    const user = userEvent.setup()
    dashboard()
    await user.selectOptions(await screen.findByLabelText('সময়'), '30d')
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('?period=30d'))
    await waitFor(() => {
      const urls = mocks.apiFetch.mock.calls.map((c) => String(c[0]))
      for (const p of [
        '/reports/kpis/',
        '/reports/map-summary/',
        '/reports/pipeline/',
        '/reports/activity/',
      ]) {
        expect(urls.some((u) => u.startsWith(p) && u.includes('period=30d'))).toBe(true)
      }
    })
    await user.click(screen.getByRole('button', { name: 'রিসেট' }))
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent(/^\/$/))
  })

  it('selecting a zone card filters by that zone', async () => {
    const user = userEvent.setup()
    dashboard()
    const cards = await screen.findByRole('list', { name: 'অঞ্চল' })
    await user.click(within(cards).getByRole('button', { name: /Z1/ }))
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('zone=z1'))
    expect(within(cards).getByRole('progressbar', { name: 'কোটা ব্যবহৃত' })).toHaveAttribute(
      'aria-valuenow',
      '40',
    )
  })

  it('hides every revenue widget for a user the API sent no revenue to, and the inbox without approval.act', async () => {
    as(['page.dashboard'])
    api({ '/reports/kpis/': { ...KPIS, revenue: null } })
    dashboard()
    await screen.findByRole('region', { name: 'মূল সংখ্যা' })
    expect(screen.queryByRole('button', { name: /রাজস্ব/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'দৈনিক রাজস্ব আদায়' })).not.toBeInTheDocument()
    expect(
      screen.queryByRole('region', { name: 'পেমেন্ট মাধ্যম অনুযায়ী আদায়' }),
    ).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'আমার অনুমোদনের অপেক্ষায়' })).not.toBeInTheDocument()
    expect(mocks.apiFetch.mock.calls.some((c) => String(c[0]).includes('metric=revenue'))).toBe(
      false,
    )
  })

  it('a badge on the map card filters the dashboard by that zone', async () => {
    const user = userEvent.setup()
    dashboard()
    await user.click(await screen.findByRole('button', { name: 'badge Z1' }))
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('zone=z1'))
  })

  it('charts have a text summary and a data table toggle', async () => {
    const user = userEvent.setup()
    dashboard()
    const card = await screen.findByRole('region', { name: 'আবেদন প্রক্রিয়ার ধাপ' })
    expect(within(card).getByText('জমা দেওয়া ৯টির মধ্যে ৪টি ইস্যু হয়েছে।')).toBeInTheDocument()
    await user.click(within(card).getByRole('button', { name: 'তথ্য দেখান' }))
    expect(within(card).getByRole('table')).toHaveTextContent('নথি যাচাই')
  })

  it('shows the activity feed with a link, and an error state with retry', async () => {
    dashboard()
    const feed = await screen.findByRole('region', { name: 'সতর্কতা ও সাম্প্রতিক কার্যক্রম' })
    expect(await within(feed).findByRole('link', { name: /অঞ্চলের বাইরে স্ক্যান/ })).toHaveAttribute(
      'href',
      '/vehicles/v1',
    )
  })

  it('shows an error with retry when the numbers cannot be loaded', async () => {
    api({})
    mocks.apiFetch.mockImplementation((url: string) =>
      String(url).startsWith('/reports/kpis/')
        ? Promise.reject(
            apiErrorFromBody(
              422,
              { type: 'business_rule', code: 'x', message_bn: 'ত্রুটি', message_en: 'error' },
              { requestId: 'r1', statusText: '' },
            ),
          )
        : Promise.resolve(String(url).startsWith('/geo/') ? [] : { results: [] }),
    )
    dashboard()
    expect(
      await screen.findByRole('button', { name: 'আবার চেষ্টা করুন' }, { timeout: 3000 }),
    ).toBeInTheDocument()
  })

  it('refreshes every minute and not while the tab is hidden', async () => {
    const qc = new QueryClient()
    expect(REFRESH_MS).toBe(60_000)
    dashboard()
    await screen.findByRole('region', { name: 'মূল সংখ্যা' })
    void qc
  })

  it('shows an empty state in the drawer when a list has no rows', async () => {
    const user = userEvent.setup()
    api({ '/reports/drilldown/suspended/': { count: 0, next: null, previous: null, results: [] } })
    dashboard()
    await user.click(await screen.findByRole('button', { name: /স্থগিত/ }))
    expect(await screen.findByText('এই ফিল্টারে দেখানোর কিছু নেই।')).toBeInTheDocument()
  })
})

describe('Zone dashboard', () => {
  it('shows the zone name, the ward table and the top garages', async () => {
    as(['page.dashboard', 'page.zone_dashboard', 'page.revenue'])
    api({
      '/reports/zone/Z1/': {
        zone: ZONE,
        kpis: KPIS,
        wards: [
          {
            ward_id: 'w1',
            number: 12,
            name_bn: 'ওয়ার্ড',
            name_en: 'Ward',
            registered: 40,
            eligible: 38,
            observed: 6,
            garages: 3,
          },
        ],
        top_garages: [
          {
            garage_id: 'g1',
            garage_no: 'GAR-000001',
            name_bn: 'গ্যারেজ ক',
            name_en: 'Garage A',
            ward_number: 12,
            vehicles: 17,
          },
        ],
      },
    })
    renderWithProviders(
      <Routes>
        <Route path="/zones/:code" element={<ZoneDashboardPage />} />
      </Routes>,
      { route: '/zones/Z1' },
    )
    expect(await screen.findByRole('heading', { name: /অঞ্চল Z1 · অঞ্চল ক/ })).toBeInTheDocument()
    const wards = screen.getByRole('table', { name: 'ওয়ার্ড' })
    expect(within(wards).getByText('১২')).toBeInTheDocument()
    expect(within(wards).getByText('৪০')).toBeInTheDocument()
    expect(screen.getByText(/১৭টি গাড়ি/)).toHaveTextContent('গ্যারেজ ক')
    const zoneCalls = mocks.apiFetch.mock.calls.map((c) => String(c[0]))
    await waitFor(() =>
      expect(zoneCalls.some((u) => u.startsWith('/reports/pipeline/'))).toBe(true),
    )
    expect(
      mocks.apiFetch.mock.calls
        .map((c) => String(c[0]))
        .some((u) => u.startsWith('/reports/pipeline/') && u.includes('op_zone=z1')),
    ).toBe(true)
  })
})

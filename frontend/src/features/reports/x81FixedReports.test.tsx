import { fireEvent, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { Route, Routes } from 'react-router'
import common from '@/locales/bn/common.json'
import { renderWithProviders } from '@/test/utils'
import FixedReportPage from './pages/FixedReportPage'
import ReportsPage from './pages/ReportsPage'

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

const CATALOG = {
  reports: [
    {
      key: 'revenue-summary',
      number: 3,
      title_bn: 'আয়ের সারসংক্ষেপ',
      title_en: 'Revenue summary',
      description_bn: 'ফি কোড, চ্যানেল, জোন ও প্রাপক অনুযায়ী আয়।',
      description_en: 'The revenue by fee code, channel, zone and payee.',
      permissions: ['report.revenue'],
      filters: ['period', 'from', 'to', 'op_zone', 'ward', 'module', 'status'],
      columns: ['breakdown', 'key', 'gross', 'refunded', 'net', 'module'],
      export_formats: ['XLSX', 'CSV', 'PDF'],
      status_options: ['UNPAID', 'PARTIAL', 'PAID', 'CANCELLED', 'REFUNDED'],
    },
    {
      key: 'registrations-by-zone-ward',
      number: 6,
      title_bn: 'জোন ও ওয়ার্ড অনুযায়ী নিবন্ধন',
      title_en: 'Registrations by zone and ward',
      description_bn: 'প্রতিটি জোন-ওয়ার্ডের সংখ্যা।',
      description_en: 'The counts per zone and ward.',
      permissions: ['report.operations'],
      filters: ['period', 'from', 'to', 'op_zone', 'ward', 'module', 'status'],
      columns: ['zone', 'ward', 'registered', 'eligible', 'overdue', 'arrears'],
      export_formats: ['XLSX', 'CSV', 'PDF'],
      status_options: ['ACTIVE', 'SUSPENDED', 'CANCELLED', 'EXPIRED'],
    },
  ],
}

const RUN = {
  key: 'revenue-summary',
  title_bn: 'আয়ের সারসংক্ষেপ',
  title_en: 'Revenue summary',
  columns: ['breakdown', 'key', 'gross', 'refunded', 'net', 'module'],
  rows: [
    {
      breakdown: 'channel',
      key: 'BKASH',
      gross: '1000.00',
      refunded: '0.00',
      net: '1000.00',
      module: 'registration',
    },
  ],
  totals: { gross: '1000.00', refunded: '0.00', net: '1000.00', row_count: 1 },
  filters: {},
}

beforeEach(() => {
  mocks.me = {
    data: {
      id: 'report-user',
      permissions: ['page.reports', 'report.operations', 'report.revenue'],
      scopes: {},
      all_scope_codes: ['page.reports', 'report.operations', 'report.revenue'],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path === '/reports/fixed/reports/') return Promise.resolve(CATALOG)
    if (path.startsWith('/reports/fixed/reports/revenue-summary/')) return Promise.resolve(RUN)
    if (path === '/reports/saved/') return Promise.resolve([])
    return Promise.resolve([])
  })
})

function renderReport() {
  return renderWithProviders(
    <Routes>
      <Route path="/reports/fixed/:key" element={<FixedReportPage />} />
    </Routes>,
    { route: '/reports/fixed/revenue-summary' },
  )
}

describe('the catalogue on the reports page', () => {
  it('lists the reports the caller may run', async () => {
    renderWithProviders(<ReportsPage />)
    // the number and the title sit in one line; Bangla digits on a Bangla page (X11)
    expect(await screen.findByText(/৩\. আয়ের সারসংক্ষেপ/)).toBeInTheDocument()
    expect(screen.getByText(/৬\. জোন ও ওয়ার্ড অনুযায়ী নিবন্ধন/)).toBeInTheDocument()
  })

  it('asks the backend for the catalogue', async () => {
    renderWithProviders(<ReportsPage />)
    await waitFor(() => {
      expect(mocks.apiFetch).toHaveBeenCalledWith('/reports/fixed/reports/')
    })
  })
})

describe('FixedReportPage', () => {
  it('shows the report title, the rows and the totals', async () => {
    renderReport()
    expect(await screen.findByText('BKASH')).toBeInTheDocument()
    // the totals tiles carry the same numbers as the row
    expect(screen.getAllByText(/১,০০০/).length).toBeGreaterThan(0)
  })

  it('prints the words the report sends for its codes (B-042)', async () => {
    mocks.apiFetch.mockImplementation((path: string) =>
      Promise.resolve(
        path.startsWith('/reports/fixed/reports/revenue-summary/')
          ? {
              ...RUN,
              value_labels: { BKASH: ['বিকাশ', 'bKash'], channel: ['মাধ্যম', 'Channel'] },
            }
          : CATALOG,
      ),
    )
    renderReport()
    expect(await screen.findByText(/^(বিকাশ|bKash)$/)).toBeInTheDocument()
    expect(screen.queryByText('BKASH')).toBeNull()
  })

  it('names a column and a total it has no text for with the words the server sends (I-42)', async () => {
    mocks.apiFetch.mockImplementation((path: string) =>
      Promise.resolve(
        path.startsWith('/reports/fixed/reports/revenue-summary/')
          ? {
              ...RUN,
              columns: [...RUN.columns, 'brand_new'],
              totals: { ...RUN.totals, newest: 3 },
              column_labels: { brand_new: ['নতুন কলাম', 'New'], newest: ['নতুন মোট', 'Newest'] },
            }
          : CATALOG,
      ),
    )
    renderReport()
    expect(await screen.findByText('নতুন কলাম')).toBeInTheDocument()
    expect(screen.getByText('নতুন মোট')).toBeInTheDocument()
  })

  it("labels the columns with the report's own labels", async () => {
    renderReport()
    expect(await screen.findByText(common.reports.columnLabels.breakdown)).toBeInTheDocument()
    // "refunded" is a column's label and a total's label — both are shown
    expect(screen.getAllByText(common.reports.columnLabels.refunded).length).toBeGreaterThan(0)
  })

  it('offers the maker only on a report that asks for it, and sends it', async () => {
    const { unmount } = renderReport()
    expect(await screen.findByText('BKASH')).toBeInTheDocument()
    expect(screen.queryByLabelText(common.reports.maker)).toBeNull()
    unmount()
    const [first, ...rest] = CATALOG.reports
    const withMaker = { ...first!, filters: [...first!.filters, 'maker'] }
    mocks.apiFetch.mockImplementation((path: string) =>
      Promise.resolve(
        path.startsWith('/reports/fixed/reports/revenue-summary/')
          ? RUN
          : { reports: [withMaker, ...rest] },
      ),
    )
    renderReport()
    fireEvent.change(await screen.findByLabelText(common.reports.maker), {
      target: { value: 'abc' },
    })
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(expect.stringContaining('maker=abc')),
    )
  })

  it('offers the common filters', async () => {
    renderReport()
    expect(await screen.findByText(common.reports.period)).toBeInTheDocument()
    expect(screen.getByText(common.reports.zones)).toBeInTheDocument()
    expect(screen.getByText(common.reports.wards)).toBeInTheDocument()
    // "module" is a filter's label and a column's label — the filter is the labelled one
    expect(screen.getAllByText(common.reports.module).length).toBeGreaterThan(0)
    expect(screen.getByText(common.reports.status)).toBeInTheDocument()
  })

  it('asks the backend for the report with the period', async () => {
    renderReport()
    await waitFor(() => {
      expect(
        mocks.apiFetch.mock.calls.some((call) =>
          String(call[0]).startsWith('/reports/fixed/reports/revenue-summary/?period=today'),
        ),
      ).toBe(true)
    })
  })

  it('shows an empty table when there are no rows', async () => {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/reports/fixed/reports/') return Promise.resolve(CATALOG)
      if (path.startsWith('/reports/fixed/reports/'))
        return Promise.resolve({ ...RUN, rows: [], totals: { row_count: 0 } })
      return Promise.resolve([])
    })
    renderReport()
    expect(await screen.findByText(common.reports.noRows)).toBeInTheDocument()
  })

  it('offers the status filter as a list of the states the report knows', async () => {
    // X8.1's review: the status was a free-text box, so the officer had to guess the spelling
    // of a state. The catalogue names the states, so the filter is a list.
    renderReport()
    const select = (await screen.findByLabelText(common.reports.status)) as HTMLSelectElement
    expect(select.tagName).toBe('SELECT')
    const values = Array.from(select.options).map((o) => o.value)
    expect(values).toContain('')
    expect(values).toContain('PAID')
    expect(values).toContain('REFUNDED')
    // the states are the catalogue's own
    expect(values).toEqual(['', 'UNPAID', 'PARTIAL', 'PAID', 'CANCELLED', 'REFUNDED'])
  })

  it('shows the money totals as money', async () => {
    // X8.1's review: the tiles showed the raw string ("1000.00") while the table showed the
    // money — so the same screen said the same number two ways.
    renderReport()
    expect(await screen.findByText('BKASH')).toBeInTheDocument()
    // the money is written as money — the taka sign is there
    const tiles = screen.getAllByText(/৳/)
    expect(tiles.length).toBeGreaterThan(0)
    // and the raw decimal string is not shown as a tile
    expect(screen.queryByText('1000.00')).not.toBeInTheDocument()
  })

  it('shows a count total as a count', async () => {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/reports/fixed/reports/') return Promise.resolve(CATALOG)
      if (path.startsWith('/reports/fixed/reports/'))
        return Promise.resolve({ ...RUN, totals: { row_count: 7 } })
      return Promise.resolve([])
    })
    renderReport()
    expect(await screen.findByText('৭')).toBeInTheDocument()
  })
})

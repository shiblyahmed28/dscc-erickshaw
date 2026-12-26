import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import en from '@/locales/en/police.json'
import bn from '@/locales/bn/police.json'
import { Toaster } from '@/shared/components/ui/sonner'
import { renderWithProviders } from '@/test/utils'
import { BookingPanel } from './components/BookingPanel'
import DashboardPage from './pages/DashboardPage'
import FleetMapPage from './pages/FleetMapPage'
import SlotsPage from './pages/SlotsPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

// Leaflet needs a real map container; these tests only look at what the page hands to it
vi.mock('@/shared/auth/useDemoDates', () => ({ useDemoDates: () => false }))
vi.mock('@/shared/map/BaseMap', () => ({
  BaseMap: ({ children }: { children: React.ReactNode }) => <div data-testid="map">{children}</div>,
}))
vi.mock('react-leaflet', () => {
  const Box = ({ children }: { children?: React.ReactNode }) => <div>{children}</div>
  return { CircleMarker: Box, GeoJSON: Box, Marker: Box, Popup: Box, Tooltip: Box }
})

const slot = {
  id: 's1',
  place: 'p1',
  place_name_bn: 'ওয়ারী কেন্দ্র',
  place_name_en: 'Wari point',
  division: 'd1',
  date: '2026-12-01',
  start_time: '10:00:00',
  end_time: '11:00:00',
  capacity: 3,
  is_open: true,
  used: 1,
  free: 2,
}
const base = {
  mode: 'SLOTS_OR_PROPOSE',
  division: { id: 'd1', name_bn: 'ওয়ারী বিভাগ', name_en: 'Wari Division' },
  can_book: true,
  slots: [slot],
  booking: null,
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue(base)
})

describe('Citizen booking panel', () => {
  it('lists the free slots and books the one the citizen picks', async () => {
    renderWithProviders(<BookingPanel applicationId="a1" />)
    const panel = await screen.findByTestId('booking-panel')
    expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/applications/a1/booking/')
    await userEvent.click(within(panel).getByRole('button', { name: bn.citizen.pick }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/applications/a1/booking/', {
        method: 'POST',
        body: { slot: 's1' },
      }),
    )
  })

  it('sends up to three proposed dates', async () => {
    renderWithProviders(<BookingPanel applicationId="a1" />)
    const panel = await screen.findByTestId('booking-panel')
    const inputs = panel.querySelectorAll('input[type="date"]')
    expect(inputs).toHaveLength(3)
    await userEvent.type(inputs[0] as HTMLElement, '2026-12-03')
    await userEvent.type(inputs[1] as HTMLElement, '2026-12-05')
    await userEvent.click(within(panel).getByRole('button', { name: bn.citizen.send }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/applications/a1/booking/', {
        method: 'POST',
        body: { dates: ['2026-12-03', '2026-12-05'], note: '' },
      }),
    )
  })

  it('shows the confirmed time and no booking form while a booking is open', async () => {
    mocks.apiFetch.mockResolvedValue({
      ...base,
      can_book: false,
      booking: {
        id: 'b1',
        status: 'CONFIRMED',
        scheduled_on: '2026-12-01',
        start_time: '10:00:00',
        place_name_bn: 'ওয়ারী কেন্দ্র',
        place_name_en: 'Wari point',
        proposed_dates: [],
      },
    })
    renderWithProviders(<BookingPanel applicationId="a1" />)
    expect(await screen.findByTestId('booking-state')).toHaveTextContent(bn.status.CONFIRMED)
    expect(screen.queryByRole('button', { name: bn.citizen.pick })).toBeNull()
    expect(screen.getByRole('button', { name: bn.citizen.cancel })).toBeInTheDocument()
  })

  it('says which time the citizen chose while the police have not confirmed it', async () => {
    mocks.apiFetch.mockResolvedValue({
      ...base,
      can_book: false,
      booking: {
        id: 'b1',
        status: 'REQUESTED',
        scheduled_on: '2026-12-27',
        start_time: '10:00:00',
        place_name_bn: 'রমনা কেন্দ্র',
        place_name_en: 'Ramna point',
        proposed_dates: [],
      },
    })
    renderWithProviders(<BookingPanel applicationId="a1" />)
    const state = await screen.findByTestId('booking-state')
    expect(state).toHaveTextContent('আপনার বেছে নেওয়া সময়: ২৭ ডিসেম্বর ২০২৬')
    expect(state).toHaveTextContent('রমনা কেন্দ্র')
  })

  it('says how many re-inspections are left after a failed inspection, and when none is', async () => {
    mocks.apiFetch.mockResolvedValue({ ...base, reinspection_left: 2 })
    const { unmount } = renderWithProviders(<BookingPanel applicationId="a1" />)
    expect(await screen.findByTestId('reinspection-left')).toHaveTextContent('২')
    unmount()
    mocks.apiFetch.mockResolvedValue({ ...base, reinspection_left: 0 })
    renderWithProviders(<BookingPanel applicationId="a1" />)
    expect(await screen.findByTestId('reinspection-left')).toHaveTextContent(
      bn.citizen.reinspectionNone,
    )
  })

  it('hides what the booking mode does not allow', async () => {
    mocks.apiFetch.mockResolvedValue({ ...base, mode: 'PROPOSE_ONLY' })
    renderWithProviders(<BookingPanel applicationId="a1" />)
    const panel = await screen.findByTestId('booking-panel')
    expect(within(panel).queryByRole('button', { name: bn.citizen.pick })).toBeNull()
    expect(panel.querySelectorAll('input[type="date"]')).toHaveLength(3)
  })

  it('tells the citizen when the ward is not linked to a division', async () => {
    mocks.apiFetch.mockResolvedValue({ ...base, division: null, slots: [] })
    renderWithProviders(<BookingPanel applicationId="a1" />)
    expect(await screen.findByRole('alert')).toHaveTextContent(bn.citizen.unrouted)
  })
})

describe('Police locale files', () => {
  it('have the same keys in Bangla and English', () => {
    const keys = (o: unknown, p = ''): string[] =>
      Object.entries(o as Record<string, unknown>).flatMap(([k, v]) =>
        typeof v === 'object' && v !== null ? keys(v, `${p}${k}.`) : [`${p}${k}`],
      )
    expect(keys(bn).sort()).toEqual(keys(en).sort())
  })
})

const counts = (v: number, e: number, x: number, n: number) => ({
  VALID: v,
  EXPIRING: e,
  EXPIRED: x,
  NONE: n,
})
const dashboard = {
  date: '2026-12-01',
  scope: {
    all: false,
    divisions: [{ id: 'd1', code: 'WARI', name_bn: 'ওয়ারী বিভাগ', name_en: 'Wari Division' }],
  },
  bookings: { waiting: 3, unassigned: 1, today: 2, next_7_days: 5, no_show_30_days: 0 },
  inspections: { open: 1, today: 2, last_30_days: { pass: 8, fail: 2, pass_rate: 0.8 } },
  countersign_queue: { count: 4, oldest_since: '2026-11-28T10:00:00Z' },
  fitness: { ...counts(10, 2, 1, 0), window_days: 60 },
  renewals: { open: 2 },
  by_division: [
    {
      id: 'd1',
      code: 'WARI',
      name_bn: 'ওয়ারী বিভাগ',
      name_en: 'Wari Division',
      waiting: 3,
      today: 2,
      pass: 8,
      fail: 2,
      queue: 4,
      fitness: counts(10, 2, 1, 0),
    },
  ],
  // X4.2: the W10 placeholder became the enforcement figures
  cases: {
    today: 1,
    this_month: 7,
    unpaid_fines: '1500.00',
    top_offences: [
      {
        offence_code: 'R19-OVERSPEED',
        title_bn: 'অতিরিক্ত গতি',
        title_en: 'Over speeding',
        count: 4,
      },
    ],
  },
  accidents: { REPORTED: 2, UNDER_INVESTIGATION: 1, CLOSED: 3, FORWARDED: 0 },
  accidents_this_month: 2,
}

describe('Police dashboard', () => {
  it('shows the division numbers, the scope and the enforcement figures', async () => {
    mocks.apiFetch.mockResolvedValue(dashboard)
    renderWithProviders(<DashboardPage />)
    expect(await screen.findByTestId('scope-line')).toHaveTextContent('ওয়ারী বিভাগ')
    expect(mocks.apiFetch).toHaveBeenCalledWith('/police/dashboard/')
    const waiting = screen.getAllByText(bn.dashboard.waiting)[0] as HTMLElement
    expect(waiting.closest('a')).toHaveAttribute('href', '/police/bookings?status=REQUESTED')
    expect(screen.getByText(bn.dashboard.passRate.replace('{{pct}}', '৮০'))).toBeInTheDocument()
    expect(screen.getByText(bn.dashboard.unpaidFines)).toBeInTheDocument()
    expect(screen.getByText(/অতিরিক্ত গতি/)).toBeInTheDocument()
    const table = screen.getByRole('table')
    expect(within(table).getByRole('rowheader', { name: 'ওয়ারী বিভাগ' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: bn.dashboard.openMap })).toHaveAttribute(
      'href',
      '/police/map',
    )
  })

  it('says all divisions for an officer with the whole city', async () => {
    mocks.apiFetch.mockResolvedValue({ ...dashboard, scope: { all: true, divisions: [] } })
    renderWithProviders(<DashboardPage />)
    expect(await screen.findByTestId('scope-line')).toHaveTextContent(bn.dashboard.scopeAll)
  })
})

describe('Police map', () => {
  const map = {
    date: '2026-12-01',
    window_days: 60,
    divisions: [],
    places: [],
    garages: [
      {
        id: 'g1',
        name_bn: 'গ্যারেজ ১',
        name_en: 'Garage 1',
        lat: 23.7,
        lon: 90.4,
        counts: counts(1, 0, 2, 0),
        total: 3,
        worst: 'EXPIRED',
      },
    ],
  }

  it('lists the garages with their counts and tells when no place has a position', async () => {
    mocks.apiFetch.mockResolvedValue(map)
    renderWithProviders(<FleetMapPage />)
    expect(await screen.findByTestId('map-summary')).toHaveTextContent('১টি গ্যারেজ')
    expect(screen.getByText(bn.map.noPlaces)).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/police/map/')
  })

  it('asks only for the states that are ticked and always keeps one', async () => {
    mocks.apiFetch.mockResolvedValue(map)
    renderWithProviders(<FleetMapPage />)
    await screen.findByTestId('map-summary')
    for (const s of ['VALID', 'NONE']) {
      await userEvent.click(screen.getByRole('checkbox', { name: bn.fitness[s as 'VALID'] }))
    }
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/police/map/?state=EXPIRING,EXPIRED'),
    )
    await userEvent.click(screen.getByRole('checkbox', { name: bn.fitness.EXPIRING }))
    await userEvent.click(screen.getByRole('checkbox', { name: bn.fitness.EXPIRED }))
    expect(screen.getByRole('checkbox', { name: bn.fitness.EXPIRED })).toBeChecked() // the last one stays
  })
})

describe('publishing inspection times (B-145)', () => {
  it('says what is wrong with the hours, and how many dates already had the time', async () => {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (init?.method === 'POST') return Promise.resolve([slot])
      return Promise.resolve(
        url.includes('places') ? [{ id: 'p1', name_bn: 'ওয়ারী কেন্দ্র', name_en: 'Wari' }] : [],
      )
    })
    renderWithProviders(
      <>
        <SlotsPage />
        <Toaster />
      </>,
    )
    const user = userEvent.setup()
    await screen.findByRole('option', { name: 'ওয়ারী কেন্দ্র' })
    await user.selectOptions(screen.getByLabelText(bn.slots.place), 'p1')
    await user.type(screen.getByLabelText(bn.slots.dates), '2027-01-04 2027-01-05')
    const submit = screen.getByRole('button', { name: bn.slots.submit })
    const end = screen.getByLabelText(bn.slots.end)
    await user.clear(end)
    await user.type(end, '09:00')
    expect(screen.getByRole('alert')).toHaveTextContent(bn.slots.endFirst)
    expect(submit).toBeDisabled()
    await user.clear(end)
    await user.type(end, '13:00')
    await user.click(submit)
    expect(await screen.findByText('১টি সময় প্রকাশ হয়েছে')).toBeInTheDocument()
    expect(
      await screen.findByText('১টি তারিখে এই সময় আগে থেকেই প্রকাশ করা আছে।'),
    ).toBeInTheDocument()
  })
})

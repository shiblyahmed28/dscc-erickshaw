import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { apiErrorFromBody } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { GarageDrawer } from './components/GarageDrawer'
import { LayerControl } from './components/LayerControl'
import { Legend } from './components/Legend'
import { MapSearch } from './components/MapSearch'
import { ZoneBadgesLayer } from './components/ZoneBadgesLayer'
import { badgeHtml, compactBadgeHtml } from './lib/badge'
import { bboxOf, loadLayers, saveLayers } from './lib/layers'
import MapPage from './pages/MapPage'
import { DEFAULT_LAYERS, type MapZone } from './types'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
// someone who may open the records the map links to
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => ({
    data: {
      permissions: ['page.vehicles', 'page.zone_dashboard'],
      scopes: {},
      all_scope_codes: [],
    },
    isError: false,
  }),
}))
vi.mock('react-leaflet', () => ({
  Marker: ({ children, title }: { children?: React.ReactNode; title?: string }) => (
    <div data-testid="marker" title={title}>
      {children}
    </div>
  ),
  Popup: ({ children }: { children?: React.ReactNode }) => (
    <div data-testid="popup">{children}</div>
  ),
  useMap: () => ({ flyTo: vi.fn(), addLayer: vi.fn(), removeLayer: vi.fn() }),
  useMapEvents: () => null,
}))
// page composition: the layers draw on a Leaflet map, so here they are plain markers of their props
vi.mock('@/shared/map/BaseMap', () => ({
  BaseMap: ({ children }: { children?: React.ReactNode }) => (
    <div data-testid="map">{children}</div>
  ),
}))
vi.mock('@/shared/map/ZoneLayer', () => ({ ZoneLayer: () => <i data-testid="layer-zones" /> }))
vi.mock('@/shared/map/GeoJsonLayer', () => ({
  GeoJsonLayer: ({ kind }: { kind: string }) => <i data-testid={`layer-${kind}`} />,
}))
vi.mock('./hooks/useViewport', () => ({
  ViewportTracker: ({ onChange }: { onChange: (v: { bbox: string; zoom: number }) => void }) => {
    // report once, like the real tracker does when the map is ready
    queueMicrotask(() => onChange({ bbox: '90.33,23.66,90.5,23.78', zoom: 12 }))
    return null
  },
}))
vi.mock('./components/GarageClusterLayer', () => ({
  GarageClusterLayer: () => <i data-testid="layer-garages" />,
}))
vi.mock('./components/HeatLayer', () => ({ HeatLayer: () => <i data-testid="layer-heat" /> }))
vi.mock('./components/ScansLayer', () => ({ ScansLayer: () => <i data-testid="layer-scans" /> }))
vi.mock('./components/PointsLayer', () => ({
  PointsLayer: ({ kind }: { kind: string }) => <i data-testid={`layer-${kind}`} />,
}))
vi.mock('./components/WardChoroplethLayer', () => ({
  WardChoroplethLayer: () => <i data-testid="layer-wards" />,
}))

const ZONE: MapZone = {
  op_zone_id: 'z1',
  code: 'Z1',
  colour_hex: '#1F6FD1',
  name_bn: 'পশ্চিম <অঞ্চল>',
  name_en: 'West',
  registered: 12,
  eligible: 10,
  observed: 3,
  active: 7,
  quota: 500,
  label_point: { lat: 23.7, lon: 90.4 },
}

function api(over: Record<string, unknown> = {}) {
  mocks.apiFetch.mockImplementation((url: string) => {
    const path = url.split('?')[0] ?? ''
    if (path in over) return Promise.resolve(over[path])
    if (path === '/reports/map-summary/')
      return Promise.resolve({
        asof: 'x',
        windows: { observed_hours: 2, active_days: 7 },
        zones: [ZONE],
        wards: [],
      })
    if (path === '/geo/areas/') return Promise.resolve([])
    if (path === '/geo/op-zones/geojson/')
      return Promise.resolve({ type: 'FeatureCollection', features: [] })
    if (path.startsWith('/geo/'))
      return Promise.resolve({ type: 'FeatureCollection', features: [] })
    if (path === '/reports/map/heat/') return Promise.resolve({ cells: [] })
    if (path === '/reports/map/scans/') return Promise.resolve({ results: [] })
    return Promise.resolve({})
  })
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  localStorage.clear()
  api()
})

describe('layer choices', () => {
  it('start from the defaults and survive a reload', () => {
    expect(loadLayers()).toEqual(DEFAULT_LAYERS)
    saveLayers({ ...DEFAULT_LAYERS, heat: true, garages: false })
    expect(loadLayers()).toMatchObject({ heat: true, garages: false, zones: true })
    localStorage.setItem('dscc.map.layers', '{not json')
    expect(loadLayers()).toEqual(DEFAULT_LAYERS)
    localStorage.setItem('dscc.map.layers', JSON.stringify({ heat: 'yes', wards: true }))
    expect(loadLayers()).toMatchObject({ heat: false, wards: true })
  })

  it('bbox is rounded outwards to 0.01 degree', () => {
    const b = {
      getWest: () => 90.3349,
      getSouth: () => 23.6651,
      getEast: () => 90.4951,
      getNorth: () => 23.7849,
    }
    expect(bboxOf(b)).toBe('90.33,23.66,90.50,23.79')
  })
})

describe('badge', () => {
  it('shows registered · eligible · observed in Bangla digits and escapes names', () => {
    const html = badgeHtml(ZONE, 'bn', { observed: 'এখন চলমান' })
    expect(html).toContain('১২ · ১০ · ৩')
    expect(html).toContain('border-color:#1F6FD1')
    expect(html).toContain('&lt;অঞ্চল&gt;')
    expect(html).not.toContain('<অঞ্চল>')
    expect(badgeHtml(ZONE, 'en', { observed: 'x' })).toContain('12 · 10 · 3')
    expect(compactBadgeHtml(ZONE, 'bn')).toContain('Z1 · <b>১২</b>')
  })

  it('opens a popup with more numbers and a link to the zone dashboard', () => {
    renderWithProviders(<ZoneBadgesLayer zones={[ZONE]} observedHours={2} />)
    const popup = screen.getByTestId('popup')
    expect(within(popup).getByText(/১২ \/ ৫০০/)).toBeInTheDocument()
    expect(within(popup).getByText(/সক্রিয়: ৭/)).toBeInTheDocument()
    expect(within(popup).getByText(/২ ঘণ্টা/)).toBeInTheDocument()
    expect(within(popup).getByRole('link', { name: 'অঞ্চল ড্যাশবোর্ড খুলুন' })).toHaveAttribute(
      'href',
      '/zones/Z1',
    )
  })

  it('a zone without a label point has no badge, and with onSelect there is no popup', async () => {
    const select = vi.fn()
    const user = userEvent.setup()
    renderWithProviders(
      <ZoneBadgesLayer
        zones={[ZONE, { ...ZONE, op_zone_id: 'z2', code: 'Z2', label_point: null }]}
        onSelect={select}
      />,
    )
    expect(screen.getAllByTestId('marker')).toHaveLength(1)
    expect(screen.queryByTestId('popup')).not.toBeInTheDocument()
    void user
  })
})

describe('LayerControl and Legend', () => {
  const base = {
    layers: DEFAULT_LAYERS,
    heatWindow: 'observed' as const,
    wardMetric: 'registered' as const,
    onWindow: vi.fn(),
    onMetric: vi.fn(),
    windows: { observed_hours: 2, active_days: 7 },
  }

  it('toggles layers, disables GPS with a hint and shows options only for the layers that use them', async () => {
    const toggle = vi.fn()
    const user = userEvent.setup()
    const { rerender } = renderWithProviders(<LayerControl {...base} onToggle={toggle} />)
    await user.click(screen.getByRole('checkbox', { name: 'ওয়ার্ড' }))
    expect(toggle).toHaveBeenCalledWith('wards')
    const gps = screen.getByRole('checkbox', { name: 'জিপিএস' })
    expect(gps).toBeDisabled()
    expect(gps.closest('label')).toHaveAttribute('title', 'জিপিএস চালু হলে পাওয়া যাবে')
    expect(screen.queryByLabelText('পর্যবেক্ষণের সময়')).not.toBeInTheDocument()
    rerender(
      <LayerControl
        {...base}
        layers={{ ...DEFAULT_LAYERS, heat: true, wards: true }}
        onToggle={toggle}
      />,
    )
    const select = screen.getByLabelText('পর্যবেক্ষণের সময়')
    expect(within(select).getByRole('option', { name: 'পর্যবেক্ষিত: গত ২ ঘণ্টা' })).toBeInTheDocument()
    expect(screen.getByLabelText('ওয়ার্ডের রঙ')).toBeInTheDocument()
    await user.selectOptions(select, '24h')
    expect(base.onWindow).toHaveBeenCalledWith('24h')
  })

  it('the legend names the zones, line styles and what "observed" means', async () => {
    const user = userEvent.setup()
    renderWithProviders(<Legend zones={[ZONE]} />)
    await user.click(screen.getByRole('button', { name: 'চিহ্নের ব্যাখ্যা' }))
    expect(screen.getByText(/Z1 · পশ্চিম/)).toBeInTheDocument()
    expect(screen.getByText('নিষিদ্ধ সড়ক')).toBeInTheDocument()
    expect(screen.getByText(/পর্যবেক্ষিত = নির্বাচিত সময়ে মাঠ স্ক্যানে/)).toBeInTheDocument()
    expect(screen.getByText(/OpenStreetMap contributors/)).toBeInTheDocument()
  })
})

describe('MapSearch', () => {
  it('finds an area by name and flies to it', async () => {
    const user = userEvent.setup()
    const onPlace = vi.fn()
    mocks.apiFetch.mockResolvedValueOnce([
      { name_en: 'Dhanmondi', name_bn: 'ধানমন্ডি', ward_number: 15, lat: 23.74, lon: 90.37 },
    ])
    renderWithProviders(<MapSearch onFound={vi.fn()} onPlace={onPlace} />)
    await user.type(screen.getByLabelText('প্লেট, এলাকা বা ওয়ার্ড'), 'ধান')
    await user.click(screen.getByRole('button', { name: 'খুঁজুন' }))
    await waitFor(() => expect(onPlace).toHaveBeenCalledWith({ lat: 23.74, lon: 90.37 }))
    expect(mocks.apiFetch).toHaveBeenCalledWith(expect.stringContaining('/geo/areas/?q='))
    expect(screen.getByRole('status')).toHaveTextContent('ধানমন্ডি')
  })

  const found = {
    registration_no: 'R1',
    vehicle_id: 'v1',
    plate_no_bn: 'গ-০০০১',
    plate_no_en: 'GA-0001',
    zone: { id: 'z1', code: 'Z1' },
    garage: {
      id: 'g1',
      garage_no: 'GAR-1',
      name_bn: 'গ্যারেজ',
      name_en: 'Garage',
      lat: 23.7,
      lon: 90.4,
    },
  }

  it('sends the typed plate and hands the garage to the map', async () => {
    api({ '/reports/map/locate/': found })
    const onFound = vi.fn()
    const user = userEvent.setup()
    renderWithProviders(<MapSearch onFound={onFound} />)
    await user.type(screen.getByLabelText('প্লেট, এলাকা বা ওয়ার্ড'), 'গ-০০০১')
    await user.click(screen.getByRole('button', { name: 'খুঁজুন' }))
    await waitFor(() => expect(onFound).toHaveBeenCalledWith(found))
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      `/reports/map/locate/?plate=${encodeURIComponent('গ-০০০১')}`,
    )
  })

  it('says so when the plate is unknown, has no garage, or the search fails', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValueOnce([]) // the area search finds nothing, then the plate search
    mocks.apiFetch.mockRejectedValueOnce(
      apiErrorFromBody(
        404,
        { type: 'not_found', code: 'not_found', message_bn: 'x', message_en: 'x' },
        { requestId: 'r', statusText: '' },
      ),
    )
    renderWithProviders(<MapSearch onFound={vi.fn()} />)
    await user.type(screen.getByLabelText('প্লেট, এলাকা বা ওয়ার্ড'), 'ZZ-9')
    await user.click(screen.getByRole('button', { name: 'খুঁজুন' }))
    expect(await screen.findByRole('status')).toHaveTextContent('আপনার আওতায় এই প্লেট নেই।')
    mocks.apiFetch.mockResolvedValueOnce([])
    mocks.apiFetch.mockResolvedValueOnce({ ...found, garage: null })
    await user.click(screen.getByRole('button', { name: 'খুঁজুন' }))
    await waitFor(() =>
      expect(screen.getByRole('status')).toHaveTextContent('এই গাড়ির কোনো গ্যারেজ নেই (অঞ্চল ১)'),
    )
    mocks.apiFetch.mockResolvedValueOnce([])
    mocks.apiFetch.mockRejectedValueOnce(new Error('boom'))
    await user.click(screen.getByRole('button', { name: 'খুঁজুন' }))
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('খোঁজা ব্যর্থ'))
  })

  it('ignores a one-character search', async () => {
    const user = userEvent.setup()
    renderWithProviders(<MapSearch onFound={vi.fn()} />)
    await user.type(screen.getByLabelText('প্লেট, এলাকা বা ওয়ার্ড'), 'a')
    await user.click(screen.getByRole('button', { name: 'খুঁজুন' }))
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })
})

describe('GarageDrawer', () => {
  it('lists the vehicles with plate links and status chips', async () => {
    api({
      '/geo/garages/g1/vehicles/': {
        garage: {
          id: 'g1',
          garage_no: 'GAR-1',
          name_bn: 'গ্যারেজ ক',
          name_en: 'Garage A',
          capacity: 20,
        },
        vehicles: [
          {
            vehicle_id: 'v1',
            registration_no: 'R1',
            plate_no_bn: 'গ-০০০১',
            plate_no_en: 'GA-0001',
            registration_status: 'ACTIVE',
            vehicle_status: 'REGISTERED',
            capacity: 4,
            owner_name_bn: 'রহিম',
            owner_name_en: 'Rahim',
          },
        ],
      },
    })
    renderWithProviders(<GarageDrawer id="g1" onClose={vi.fn()} />)
    const dialog = await screen.findByRole('dialog')
    expect(await within(dialog).findByRole('link', { name: 'গ-০০০১' })).toHaveAttribute(
      'href',
      '/vehicles/v1',
    )
    expect(within(dialog).getByText('সক্রিয়')).toBeInTheDocument()
    expect(within(dialog).getByText('ধারণক্ষমতা ২০ · ১টি গাড়ি দেখানো হচ্ছে')).toBeInTheDocument()
  })

  it('shows an empty state', async () => {
    api({
      '/geo/garages/g2/vehicles/': {
        garage: { id: 'g2', garage_no: 'G', name_bn: 'x', name_en: 'x', capacity: 1 },
        vehicles: [],
      },
    })
    renderWithProviders(<GarageDrawer id="g2" onClose={vi.fn()} />)
    expect(await screen.findByText('আপনার আওতায় এই গ্যারেজের কোনো গাড়ি নেই।')).toBeInTheDocument()
  })
})

describe('MapPage', () => {
  it('draws the default layers, asks the server only for the layers that are on, and keeps choices after a reload', async () => {
    const user = userEvent.setup()
    const first = renderWithProviders(<MapPage />)
    expect(await screen.findByTestId('layer-zones')).toBeInTheDocument()
    expect(screen.getByTestId('layer-garages')).toBeInTheDocument()
    expect(screen.queryByTestId('layer-heat')).not.toBeInTheDocument()
    await waitFor(() => {
      const urls = mocks.apiFetch.mock.calls.map((c) => String(c[0]))
      expect(
        urls.some(
          (u) =>
            u.startsWith('/geo/routes/geojson/') &&
            u.includes('bbox=90.33,23.66,90.5,23.78') &&
            u.includes('zoom=12'),
        ),
      ).toBe(true)
      expect(urls.some((u) => u.startsWith('/geo/charging-points/'))).toBe(false)
      expect(urls.some((u) => u.startsWith('/reports/map/heat/'))).toBe(false)
    })
    await user.click(screen.getByRole('checkbox', { name: 'পর্যবেক্ষণের তাপচিত্র' }))
    await user.click(screen.getByRole('checkbox', { name: 'গ্যারেজ' }))
    expect(await screen.findByTestId('layer-heat')).toBeInTheDocument()
    expect(screen.queryByTestId('layer-garages')).not.toBeInTheDocument()
    await waitFor(() =>
      expect(
        mocks.apiFetch.mock.calls.some((c) =>
          String(c[0]).startsWith('/reports/map/heat/?window=observed'),
        ),
      ).toBe(true),
    )
    await user.selectOptions(screen.getByLabelText('পর্যবেক্ষণের সময়'), '24h')
    await waitFor(() =>
      expect(
        mocks.apiFetch.mock.calls.some((c) =>
          String(c[0]).startsWith('/reports/map/heat/?window=24h'),
        ),
      ).toBe(true),
    )
    first.unmount()
    renderWithProviders(<MapPage />)
    expect(await screen.findByTestId('layer-heat')).toBeInTheDocument()
    expect(screen.queryByTestId('layer-garages')).not.toBeInTheDocument()
  })

  it('has the search, the legend and the badges', async () => {
    renderWithProviders(<MapPage />)
    expect(
      await screen.findByRole('search', { name: 'প্লেট, এলাকা বা ওয়ার্ড খুঁজুন' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'চিহ্নের ব্যাখ্যা' })).toBeInTheDocument()
    expect(await screen.findByTestId('marker')).toHaveAttribute('title', 'Z1 পশ্চিম <অঞ্চল>')
  })
})

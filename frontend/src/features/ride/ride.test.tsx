import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/ride.json'
import { renderWithProviders } from '@/test/utils'
import type { Tariff } from './api/rideApi'
import { polygonOf } from './corners'
import RidePlacesPage from './pages/RidePlacesPage'
import RideDriverPage from './pages/RideDriverPage'
import RidersPage from './pages/RidersPage'
import { ConsentList } from './components/ConsentList'
import TariffPage from './pages/TariffPage'
import { badFields, blankForm, bodyOf, dhakaField, formOf } from './tariffForm'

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
// the map needs a layout engine the test DOM does not have; a click on it is the button "map"
let clickMap: (e: { latlng: { lat: number; lng: number } }) => void = () => undefined
vi.mock('@/shared/map/BaseMap', () => ({
  BaseMap: ({ children, label }: { children: React.ReactNode; label?: string }) => (
    <div role="region" aria-label={label}>
      {children}
    </div>
  ),
}))
vi.mock('react-leaflet', () => ({
  CircleMarker: ({ children }: { children?: React.ReactNode }) => <i>{children}</i>,
  Tooltip: ({ children }: { children: React.ReactNode }) => <b>{children}</b>,
  GeoJSON: ({ children }: { children?: React.ReactNode }) => <i>{children}</i>,
  Polygon: () => <i data-testid="drawn" />,
  useMapEvents: (on: { click: typeof clickMap }) => {
    clickMap = on.click
    return null
  },
}))

const TARIFF: Tariff = {
  id: 't1',
  version_no: 1,
  status: 'DRAFT',
  state: 'DRAFT',
  effective_from: '2027-01-05T16:00:00Z',
  base_fare: '30.00',
  base_km: '1.00',
  per_km: '12.50',
  per_wait_min: '1.00',
  free_wait_min: 3,
  min_fare: '30.00',
  booking_fee: '0.00',
  prebook_fee: '10.00',
  night_start: '22:00:00',
  night_end: '06:00:00',
  night_multiplier: '1.25',
  zone_multiplier: { Z1: '1.20' },
  rounding: 5,
  cancel_fee_after_arrival: '0.00',
  note: 'first',
  created_at: '2026-12-26T10:00:00Z',
  updated_at: '2026-12-26T11:22:33.123456Z',
  created_by_name: 'করিম',
  approved_at: null,
  approved_by_name: '',
  can_approve: true,
}
const CALCULATION = {
  distance_m: 3100,
  duration_s: null,
  approximate: false,
  fare: '60.00',
  breakdown: {
    base_fare: '30.00',
    distance_fare: '26.25',
    min_fare_applied: false,
    night: false,
    night_multiplier: '1',
    zone_multiplier: '1',
    booking_fee: '0.00',
    prebook_fee: '0.00',
    rounding_added: '3.75',
    fare: '60.00',
  },
}
const PLACE = {
  id: 'p1',
  name_bn: 'সদরঘাট',
  name_en: 'Sadarghat',
  lat: 23.7085,
  lng: 90.4125,
  zone_code: 'Z1',
  sort: 10,
  is_active: true,
}
const AREA = {
  id: 'a1',
  code: 'DSCC',
  name_bn: 'ঢাকা দক্ষিণ',
  name_en: 'Dhaka South',
  is_active: true,
  boundary: { type: 'MultiPolygon', coordinates: [] },
}

type Call = [string, { method?: string; body?: Record<string, unknown> } | undefined]
const calls = () => mocks.apiFetch.mock.calls as Call[]
const written = (method: string, path: string) =>
  calls().find(([p, o]) => o?.method === method && p === path)?.[1]?.body

function as(...permissions: string[]) {
  mocks.me = {
    data: { id: 'u', permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}

function serve(rows: Tariff[]) {
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path.startsWith('/ride/admin/tariffs/calculate/')) return Promise.resolve(CALCULATION)
    if (path === '/ride/admin/tariffs/?in_force=true') {
      const now = rows.filter((r) => r.state === 'IN_FORCE')
      return Promise.resolve({ count: now.length, results: now })
    }
    if (path.startsWith('/ride/admin/tariffs/?'))
      return Promise.resolve({ count: rows.length, results: rows })
    if (path === '/ride/admin/places/') return Promise.resolve([PLACE])
    if (path === '/ride/admin/areas/') return Promise.resolve([AREA])
    if (path.startsWith('/geo/op-zones')) return Promise.resolve([])
    return Promise.resolve({})
  })
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  serve([TARIFF])
})

describe('the tariff form', () => {
  it('keeps the time of Dhaka on the way in and out', () => {
    const form = formOf(TARIFF)
    expect(form.effective_from).toBe('2027-01-05T22:00')
    expect(bodyOf(form)).toMatchObject({
      effective_from: '2027-01-05T22:00:00+06:00',
      night_start: '22:00',
      free_wait_min: 3,
      rounding: 5,
      zone_multiplier: { Z1: '1.20' },
    })
    expect(dhakaField('2026-12-31T19:30:00Z')).toBe('2027-01-01T01:30')
  })

  it('a copy starts tomorrow and leaves the note', () => {
    const copy = formOf(TARIFF, new Date('2026-12-26T06:00:00Z'))
    expect(copy.effective_from).toBe('2026-12-27T12:00')
    expect(copy.note).toBe('')
    expect(copy.per_km).toBe('12.50')
  })

  it('reads Bangla digits and names what is missing', () => {
    const form = { ...formOf(TARIFF), base_fare: '৩৫', per_km: '১২.৫০' }
    expect(bodyOf(form)).toMatchObject({ base_fare: '35', per_km: '12.50' })
    const blank = blankForm(new Date())
    expect(badFields(blank)).toEqual(['base_fare', 'base_km', 'per_km', 'min_fare'])
    expect(bodyOf(blank)).toBeNull()
    expect(badFields({ ...form, night_multiplier: '0.5', zones: { Z1: 'x' } })).toEqual([
      'night_multiplier',
      'zone:Z1',
    ])
  })
})

describe('the tariff page', () => {
  it('approves a draft after a question', async () => {
    as('ride.view', 'ride.tariff.approve')
    renderWithProviders(<TariffPage />)
    await userEvent.click(await screen.findByRole('button', { name: bn.tariff.approve }))
    const box = await screen.findByRole('dialog')
    // every number is there, not only the first two
    for (const n of ['১২.৫', '১.২৫', '১.২০', '২২:০০']) expect(box).toHaveTextContent(n)
    await userEvent.click(within(box).getByRole('button', { name: bn.tariff.approve }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/ride/admin/tariffs/t1/approve/', {
        method: 'POST',
        body: { seen: TARIFF.updated_at },
      }),
    )
  })

  it('shows the writer no approve button, and a reader no button at all', async () => {
    serve([{ ...TARIFF, can_approve: false }])
    as('ride.view')
    renderWithProviders(<TariffPage />)
    expect(await screen.findByText(bn.tariff.states.DRAFT)).toBeInTheDocument()
    for (const name of [bn.tariff.approve, bn.tariff.change, bn.tariff.retire, bn.tariff.new])
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
    expect(await screen.findByText(bn.tariff.noneInForce)).toBeInTheDocument()
  })

  it('an approved version offers no change', async () => {
    serve([{ ...TARIFF, status: 'APPROVED', state: 'IN_FORCE', can_approve: false }])
    as('ride.view', 'ride.tariff.edit')
    renderWithProviders(<TariffPage />)
    expect(await screen.findByText(bn.tariff.states.IN_FORCE)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: bn.tariff.change })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: bn.tariff.retire })).not.toBeInTheDocument()
  })

  it('changes a draft and shows the fare of the numbers as they are typed', async () => {
    as('ride.view', 'ride.tariff.edit')
    renderWithProviders(<TariffPage />)
    await userEvent.click(await screen.findByRole('button', { name: bn.tariff.change }))
    const base = screen.getByLabelText(bn.field.base_fare)
    await userEvent.clear(base)
    await userEvent.type(base, '৪০')
    await waitFor(() => expect(written('POST', '/ride/admin/tariffs/calculate/')).toBeDefined())
    await waitFor(() =>
      expect(
        calls().some(
          ([, o]) => (o?.body?.tariff as { base_fare?: string } | undefined)?.base_fare === '40',
        ),
      ).toBe(true),
    )
    expect(await screen.findByTestId('ride-calc-fare')).toHaveTextContent('৬০')
    await userEvent.click(screen.getByRole('button', { name: bn.form.save }))
    await waitFor(() =>
      expect(written('PATCH', '/ride/admin/tariffs/t1/')).toMatchObject({ base_fare: '40' }),
    )
  })

  it('does not save while a number is wrong', async () => {
    serve([])
    as('ride.view', 'ride.tariff.edit')
    renderWithProviders(<TariffPage />)
    await screen.findByText(bn.tariff.none)
    const start = screen.getByRole('button', { name: bn.tariff.new })
    await waitFor(() => expect(start).toBeEnabled())
    await userEvent.click(start)
    expect(screen.getByText(bn.calc.fillForm)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: bn.form.save }))
    expect(screen.getAllByText(bn.form.badNumber)).toHaveLength(4)
    expect(written('POST', '/ride/admin/tariffs/')).toBeUndefined()
  })
})

describe('places and service areas', () => {
  it('a click on the map places a landmark', async () => {
    as('ride.view', 'settings.dscc.ride')
    renderWithProviders(<RidePlacesPage />)
    await userEvent.click(await screen.findByRole('button', { name: bn.places.newPlace }))
    const save = screen.getByRole('button', { name: bn.form.save })
    await userEvent.type(screen.getByLabelText(bn.places.nameBn), 'গুলিস্তান')
    await userEvent.type(screen.getByLabelText(bn.places.nameEn), 'Gulistan')
    expect(save).toBeDisabled()
    clickMap({ latlng: { lat: 23.7265, lng: 90.412 } })
    await waitFor(() => expect(save).toBeEnabled())
    await userEvent.click(save)
    await waitFor(() =>
      expect(written('POST', '/ride/admin/places/')).toMatchObject({
        name_en: 'Gulistan',
        lat: 23.7265,
        lng: 90.412,
        is_active: true,
      }),
    )
  })

  it('an area is drawn corner by corner', async () => {
    as('ride.view', 'settings.dscc.ride')
    renderWithProviders(<RidePlacesPage />)
    await userEvent.click(await screen.findByRole('tab', { name: bn.places.tabAreas }))
    await userEvent.click(await screen.findByRole('button', { name: bn.places.newArea }))
    await userEvent.type(screen.getByLabelText(bn.places.code), 'old')
    await userEvent.type(screen.getByLabelText(bn.places.nameBn), 'পুরান ঢাকা')
    await userEvent.type(screen.getByLabelText(bn.places.nameEn), 'Old Dhaka')
    const save = screen.getByRole('button', { name: bn.form.save })
    for (const [lat, lng] of [
      [23.7, 90.4],
      [23.7, 90.42],
      [23.72, 90.42],
    ] as const) {
      expect(save).toBeDisabled()
      clickMap({ latlng: { lat, lng } })
      await screen.findByRole('button', { name: bn.places.undoCorner })
    }
    await waitFor(() => expect(save).toBeEnabled())
    await userEvent.click(save)
    await waitFor(() => expect(written('POST', '/ride/admin/areas/')).toBeDefined())
    const body = written('POST', '/ride/admin/areas/') as {
      code: string
      boundary: { coordinates: number[][][] }
    }
    expect(body.code).toBe('OLD')
    expect(body.boundary.coordinates[0]).toHaveLength(4) // closed
  })

  it('a reader changes nothing', async () => {
    as('ride.view')
    renderWithProviders(<RidePlacesPage />)
    expect((await screen.findAllByText('সদরঘাট')).length).toBeGreaterThan(0)
    expect(screen.queryByRole('button', { name: bn.places.newPlace })).not.toBeInTheDocument()
  })

  it('two corners are not an area', () => {
    expect(
      polygonOf([
        { lon: 1, lat: 1 },
        { lon: 2, lat: 2 },
      ]),
    ).toBe('')
  })
})

const CONSENT = {
  id: 'c1',
  driver_name_bn: 'রহিম',
  driver_name_en: 'Rahim',
  licence_no: 'DL-1',
  method: 'OWNER_OTP',
  valid_until: '2027-03-26',
  created_at: '2026-12-26T10:00:00Z',
}
const DRIVER = {
  id: 'd1',
  status: 'APPROVED',
  reason: '',
  name_bn: 'রহিম',
  name_en: 'Rahim',
  licence_no: 'DL-1',
  licence_id: 'l1',
  person_id: 'p1',
  licence_status: 'ACTIVE',
  licence_valid_until: '2030-01-01',
  mobile: '+8801712000021',
  decided_at: '2026-12-26T10:00:00Z',
  decided_by_name: '',
  created_at: '2026-12-26T10:00:00Z',
  links: [
    {
      id: 'c1',
      registration_no: 'R-1',
      plate_no_bn: 'ক-১',
      plate_no_en: 'KA-1',
      method: 'OWNER_OTP',
      valid_until: null,
      usable: false,
      problems: [{ code: 'RIDE_VEHICLE_FINES', message_bn: 'জরিমানা বাকি', message_en: 'Fines' }],
      vehicle_id: 'v1',
      owner_name_bn: 'করিম',
      owner_name_en: 'Karim',
      created_at: '2026-12-26T10:00:00Z',
      revoked_at: null,
      revoke_reason: '',
    },
  ],
}

describe('drivers and riders (RD1.2)', () => {
  it('suspends a driver only with a reason, and says what is wrong with an e-rickshaw', async () => {
    as('ride.view', 'ride.manage_drivers')
    mocks.apiFetch.mockResolvedValue(DRIVER)
    renderWithProviders(<RideDriverPage />)
    expect(await screen.findByText('জরিমানা বাকি')).toBeInTheDocument()
    expect(screen.getByText(new RegExp(bn.drivers.byRule))).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: bn.drivers.do.suspend }))
    const box = await screen.findByRole('dialog')
    const go = within(box).getByRole('button', { name: bn.drivers.do.suspend })
    expect(go).toBeDisabled()
    await userEvent.type(within(box).getByRole('textbox'), 'অভিযোগ')
    await userEvent.click(go)
    await waitFor(() =>
      expect(
        calls().some(([p, o]) => p.endsWith('/suspend/') && o?.body?.reason === 'অভিযোগ'),
      ).toBe(true),
    )
  })

  it('a reader of the driver page decides nothing', async () => {
    as('ride.view')
    mocks.apiFetch.mockResolvedValue(DRIVER)
    renderWithProviders(<RideDriverPage />)
    await screen.findByText('জরিমানা বাকি')
    for (const name of [bn.drivers.do.suspend, bn.drivers.do.unlink])
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
  })

  it('searches a rider in the body, never in the address', async () => {
    as('ride.view', 'ride.manage_riders')
    mocks.apiFetch.mockResolvedValue({ count: 0, results: [] })
    renderWithProviders(<RidersPage />)
    await userEvent.type(screen.getByLabelText(bn.riders.mobile), '০১৭১২০০০০২১')
    await userEvent.click(screen.getByRole('button', { name: bn.riders.search }))
    await waitFor(() =>
      expect(calls().some(([, o]) => o?.body?.mobile === '01712000021')).toBe(true),
    )
    expect(calls().every(([p]) => !p.includes('1712'))).toBe(true)
  })

  it('the owner removes a driver; nothing is shown while there is none', async () => {
    mocks.apiFetch.mockResolvedValue([CONSENT])
    const { unmount } = renderWithProviders(<ConsentList vehicleId="v1" portal="citizen" canEnd />)
    await userEvent.click(await screen.findByRole('button', { name: /রহিম/ }))
    const box = await screen.findByRole('dialog')
    await userEvent.click(within(box).getByRole('button', { name: bn.consent.remove }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/vehicles/v1/ride-drivers/c1/', {
        method: 'DELETE',
      }),
    )
    unmount()
    mocks.apiFetch.mockResolvedValue([])
    renderWithProviders(<ConsentList vehicleId="v2" portal="citizen" canEnd />)
    await waitFor(() => expect(calls().some(([p]) => p.includes('/v2/'))).toBe(true))
    expect(screen.queryByRole('region', { name: bn.consent.title })).not.toBeInTheDocument()
  })
})

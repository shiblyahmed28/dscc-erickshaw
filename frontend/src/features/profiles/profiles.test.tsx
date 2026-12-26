import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { Timeline } from '@/shared/components/Timeline'
import { renderWithProviders } from '@/test/utils'
import { NidMeter } from './components/NidMeter'
import DriverProfilePage from './pages/DriverProfilePage'
import OwnerProfilePage from './pages/OwnerProfilePage'
import VehicleProfilePage from './pages/VehicleProfilePage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))
vi.mock('@/shared/map/BaseMap', () => ({ BaseMap: () => <div data-testid="map" /> }))
vi.mock('react-leaflet', () => ({ CircleMarker: () => null }))
vi.mock('@/features/vehicles/components/PhotoGrid', () => ({ PhotoGrid: () => <div>photos</div> }))
vi.mock('@/features/vehicles/components/AssignDriverDialog', () => ({
  AssignDriverDialog: () => null,
}))
vi.mock('@/features/vehicles/components/AssignGarageDialog', () => ({
  AssignGarageDialog: () => null,
}))
vi.mock('@/features/person/components/NidValue', () => ({
  NidValue: ({ nid }: { nid: string }) => <span>{nid}</span>,
}))

const person = (over: Record<string, unknown> = {}) => ({
  person_id: 'p-owner',
  name_bn: 'করিম মিয়া',
  name_en: 'KARIM MIA',
  nid: '1987654324567',
  photo_file: null,
  photo_source: '',
  mobile: '01712344521',
  age: 38,
  occupation: 'ব্যবসা',
  education: 'PRIMARY',
  marital_status: 'MARRIED',
  dependants_count: 3,
  present_address: 'ঢাকা',
  permanent_address: 'কুমিল্লা',
  owner_no: 'OWN-2026-000001',
  driver_no: null,
  ...over,
})
const zone = { id: 'z9', code: 'Z9', name_bn: 'অঞ্চল গ', name_en: 'Zone GA', colour_hex: '#2e7d32' }
const vehicleRow = (id: string, chassis: string) => ({
  id,
  chassis_no: chassis,
  motor_no: `M-${chassis}`,
  model_name: 'S4',
  manufacturer_name_text: '',
  passenger_capacity: 4,
  status: 'DRAFT',
  op_zone: zone,
})

const VEHICLE_PROFILE = {
  vehicle: {
    ...vehicleRow('v1', 'CH-1'),
    controller_no: '',
    body_colour: 'নীল',
    manufacture_year: 2025,
    insurance_policy_no: '',
    battery_type: 'Li-ion',
    battery_count: 4,
    created_at: '2026-11-01T10:00:00+06:00',
  },
  registration: null,
  fitness: null,
  dues: null,
  owner: { ...person(), since: '2026-11-01', vehicle_count: 2 },
  garage: {
    id: 'g1',
    link_id: 'l1',
    garage_no: 'GAR-1',
    name_bn: 'গ্যারেজ',
    name_en: 'Garage',
    ward_number: 7,
    op_zone_code: 'Z9',
    owner_person_id: 'p-owner',
    owner_is_vehicle_owner: true,
    location: { lon: 90.4, lat: 23.7 },
    capacity: 10,
    has_charging: true,
    charging_licence_no: '',
    charging_licence_valid_to: null,
    since: '2026-11-02',
  },
  drivers: [
    {
      ...person({
        person_id: 'p-drv',
        name_bn: 'সালাম',
        name_en: 'SALAM',
        driver_no: 'DRV-1',
        owner_no: null,
      }),
      assignment_id: 'a1',
      shift: 'DAY',
      since: '2026-11-03',
      driver_is_owner: false,
    },
    {
      ...person({ driver_no: 'DRV-2' }),
      assignment_id: 'a2',
      shift: 'NIGHT',
      since: '2026-11-03',
      driver_is_owner: true,
    },
  ],
  photos: [],
  documents: [],
  applications: [
    {
      id: 'ap1',
      application_no: 'APP-2026-000001',
      type: 'NEW',
      state: 'UNDER_DSCC_VERIFICATION',
      created_at: '2026-11-05T10:00:00+06:00',
      link: '/applications/ap1',
    },
  ],
  eligibility: { status: 'NOT_REGISTERED', reasons: [] },
}

const TIMELINE = {
  items: [
    {
      at: '2026-11-05T10:00:00+06:00',
      kind: 'vehicle',
      title_bn: 'যানবাহন নিবন্ধিত',
      title_en: 'Vehicle recorded',
      actor: { id: 'u1', name_bn: 'অফিসার', name_en: 'Officer' },
      link: null,
    },
  ],
  next_before: null,
}

function owner(over: Record<string, unknown> = {}) {
  return {
    person: person(),
    over_limit_flag: false,
    nid_meter: { count: 3, limit: 5, mode: 'WARN', level: 'OK' },
    vehicles: [vehicleRow('v1', 'CH-1')],
    hidden_vehicle_count: 2,
    garages: [],
    drivers: [],
    is_driver: false,
    documents: [],
    applications: [],
    renewals: [],
    totals: null,
    ...over,
  }
}

function driver(over: Record<string, unknown> = {}) {
  return {
    person: person({ person_id: 'p-drv', name_bn: 'সালাম', driver_no: 'DRV-1', owner_no: null }),
    driver_no: 'DRV-1',
    licence_applications: [
      {
        id: 'dl1',
        application_no: 'DLA-2026-000006',
        state: 'ISSUED',
        submitted_at: '2026-11-01T10:00:00+06:00',
      },
    ],
    blood_group: 'O+',
    training_status: 'COMPLETED',
    trainings: [],
    card: { card_no: null, status: 'NOT_ISSUED', issued_on: null, history: [], can_reissue: false },
    vehicles: [
      { ...vehicleRow('v1', 'CH-1'), shift: 'DAY', since: '2026-11-03', driver_is_owner: true },
    ],
    hidden_vehicle_count: 0,
    is_owner: true,
    documents: [],
    applications: [],
    ...over,
  }
}

function routeApi(map: Record<string, unknown>) {
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    const key = `${init?.method ?? 'GET'} ${url.split('?')[0]}`
    if (key in map) return Promise.resolve(map[key])
    if (url.includes('/timeline/')) return Promise.resolve(TIMELINE)
    return Promise.reject(new Error(`unexpected ${key}`))
  })
}

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['page.vehicles', 'page.owners', 'page.drivers', 'page.applications'])
})

describe('NidMeter', () => {
  it.each([
    ['OK', 3, 'সীমার মধ্যে'],
    ['AT_LIMIT', 5, 'সীমায় পৌঁছেছে'],
    ['OVER', 6, 'সীমা ছাড়িয়েছে'],
  ] as const)('%s is shown as text and as a data level', (level, count, text) => {
    const { container } = renderWithProviders(
      <NidMeter meter={{ count, limit: 5, mode: 'WARN', level }} />,
    )
    expect(screen.getByText(text)).toBeInTheDocument()
    expect(container.querySelector(`[data-level="${level}"]`)).not.toBeNull()
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', String(count))
  })

  it('writes the count in Bangla digits', () => {
    renderWithProviders(<NidMeter meter={{ count: 3, limit: 5, mode: 'WARN', level: 'OK' }} />)
    expect(screen.getByText('৩/৫')).toBeInTheDocument()
  })
})

describe('Timeline', () => {
  it('shows entries newest first and asks for more', async () => {
    const more = vi.fn()
    renderWithProviders(
      <Timeline
        hasMore
        onLoadMore={more}
        items={[
          { ...TIMELINE.items[0]!, title_bn: 'নতুন', title_en: 'New' },
          {
            ...TIMELINE.items[0]!,
            at: '2026-11-01T10:00:00+06:00',
            title_bn: 'পুরোনো',
            title_en: 'Old',
          },
        ]}
      />,
    )
    const items = screen.getAllByRole('listitem')
    expect(items[0]).toHaveTextContent('নতুন')
    expect(items[1]).toHaveTextContent('পুরোনো')
    expect(items[0]).toHaveTextContent('অফিসার')
    await userEvent.click(screen.getByRole('button', { name: 'আরও দেখুন' }))
    expect(more).toHaveBeenCalled()
  })

  it('says so when nothing is recorded', () => {
    renderWithProviders(<Timeline items={[]} />)
    expect(screen.getByText('এখনও কিছু নথিভুক্ত হয়নি।')).toBeInTheDocument()
  })
})

describe('Vehicle profile', () => {
  function open(profile = VEHICLE_PROFILE) {
    routeApi({ 'GET /fleet/vehicles/v1/profile/': profile })
    return renderWithProviders(
      <Routes>
        <Route path="/vehicles/:id" element={<VehicleProfilePage />} />
      </Routes>,
      { route: '/vehicles/v1' },
    )
  }

  it('shows every section, the badges and "not registered", with later parts as dashes', async () => {
    open()
    expect(await screen.findByRole('heading', { name: 'CH-1', level: 2 })).toBeInTheDocument()
    expect(screen.getAllByText('নিবন্ধিত নয়').length).toBeGreaterThan(0)
    for (const name of ['নিবন্ধন', 'ফিটনেস']) {
      expect(screen.getByRole('region', { name })).toHaveTextContent('—')
    }
    // dues are filled since P4.1: with no registration there is nothing owed
    expect(screen.getByRole('region', { name: 'পাওনা' })).toHaveTextContent(
      'কোনো বকেয়া নথিভুক্ত নেই।',
    )
    expect(screen.getByText('গ্যারেজের মালিক = গাড়ির মালিক')).toBeInTheDocument()
    expect(screen.getAllByText('মালিক-চালক').length).toBeGreaterThan(0)
    expect(screen.getByRole('link', { name: 'APP-2026-000001' })).toHaveAttribute(
      'href',
      '/applications/ap1',
    )
  })

  it('links the owner and each driver to their own profile and shows their data in full', async () => {
    open()
    const owner = await screen.findByRole('region', { name: 'মালিক' })
    expect(within(owner).getByRole('link', { name: 'করিম মিয়া' })).toHaveAttribute(
      'href',
      '/owners/p-owner',
    )
    const drivers = screen.getByRole('region', { name: 'চালক' })
    expect(within(drivers).getByRole('link', { name: 'সালাম' })).toHaveAttribute(
      'href',
      '/drivers/p-drv',
    )
    expect(drivers).toHaveTextContent('1987654324567')
    expect(screen.queryByText(/999\d{7}/)).toBeNull()
  })

  it('has no garage or owner when there are none (null, not an error)', async () => {
    open({
      ...VEHICLE_PROFILE,
      owner: null as never,
      garage: null as never,
      drivers: [],
      documents: [],
      applications: [],
    })
    expect(await screen.findByText('এখনও প্রাথমিক গ্যারেজ নেই।')).toBeInTheDocument()
    expect(screen.getByText('কোনো আবেদন নেই।')).toBeInTheDocument()
  })

  it('shows the not-found state for an unknown vehicle', async () => {
    mocks.apiFetch.mockRejectedValue(
      new ApiError({
        status: 404,
        type: 'not_found',
        code: 'not_found',
        messageBn: 'পাওয়া যায়নি',
        messageEn: 'not found',
      }),
    )
    renderWithProviders(
      <Routes>
        <Route path="/vehicles/:id" element={<VehicleProfilePage />} />
      </Routes>,
      { route: '/vehicles/zzz' },
    )
    expect(await screen.findByRole('alert')).toBeInTheDocument()
  })
})

describe('Owner profile', () => {
  function open(data: unknown) {
    routeApi({ 'GET /person/owners/p-owner/summary/': data })
    return renderWithProviders(
      <Routes>
        <Route path="/owners/:id" element={<OwnerProfilePage />} />
      </Routes>,
      { route: '/owners/p-owner' },
    )
  }

  it('shows the meter, the visible vehicles and the hidden count, never a hidden row', async () => {
    open(owner())
    expect(await screen.findByText('৩/৫')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'CH-1' })).toHaveAttribute('href', '/vehicles/v1')
    expect(screen.getByTestId('hidden-vehicles')).toHaveTextContent('+২টি অন্য অঞ্চলে')
    expect(screen.queryByText('CH-2')).toBeNull()
  })

  it('shows no hidden-count line when everything is visible, and the owner-driver link', async () => {
    open(owner({ hidden_vehicle_count: 0, is_driver: true }))
    await screen.findByText('৩/৫')
    expect(screen.queryByTestId('hidden-vehicles')).toBeNull()
    expect(screen.getByRole('link', { name: 'মালিক-চালক' })).toHaveAttribute(
      'href',
      '/drivers/p-owner',
    )
  })

  it('flags an owner over the NID limit in red text', async () => {
    open(
      owner({
        over_limit_flag: true,
        nid_meter: { count: 6, limit: 5, mode: 'WARN', level: 'OVER' },
      }),
    )
    await screen.findByText('৬/৫')
    expect(screen.getAllByText('এনআইডি সীমা ছাড়িয়েছে').length).toBeGreaterThan(0)
    expect(screen.getByText('সীমা ছাড়িয়েছে')).toBeInTheDocument()
  })

  it('lists the renewal request numbers with their vehicle', async () => {
    open(
      owner({
        renewals: [
          {
            request_no: 'REN-2027-000001',
            registration_no: 'DSCC-ER-2026-000001',
            vehicle_id: 'v1',
            status: 'OPEN',
            period_start: '2027-11-01',
            period_end: '2028-10-31',
          },
        ],
      }),
    )
    expect(await screen.findByText('REN-2027-000001')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'DSCC-ER-2026-000001' })).toHaveAttribute(
      'href',
      '/vehicles/v1',
    )
  })
})

describe('Driver profile', () => {
  function open(data: unknown, extra: Record<string, unknown> = {}) {
    routeApi({ 'GET /person/drivers/p-drv/summary/': data, ...extra })
    return renderWithProviders(
      <Routes>
        <Route path="/drivers/:id" element={<DriverProfilePage />} />
      </Routes>,
      { route: '/drivers/p-drv' },
    )
  }

  it('issues a first card for a user who may, and not for one who may not', async () => {
    as(['page.drivers', 'driver.issue_card'])
    open(driver(), { 'POST /person/drivers/p-drv/issue-card/': { version: 1 } })
    const issue = await screen.findByRole('button', { name: 'কার্ড ইস্যু করুন' })
    await userEvent.click(issue)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/person/drivers/p-drv/issue-card/',
        expect.objectContaining({ method: 'POST', body: { reason: '', previous_status: 'LOST' } }),
      ),
    )
  })

  it('shows the driving licence applications, and warns when there is none', async () => {
    as(['page.drivers'])
    const first = open(driver())
    expect(await screen.findByText('DLA-2026-000006')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).toBeNull()
    first.unmount()
    open(driver({ licence_applications: [] }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'এই চালকের কোনো ড্রাইভিং লাইসেন্স আবেদন নেই',
    )
  })

  it('lists the request numbers of the driver', async () => {
    as(['page.drivers', 'page.applications'])
    open(
      driver({
        applications: [
          {
            id: 'a1',
            application_no: 'DRC-2026-000007',
            state: 'COLLECTED',
            created_at: '2026-11-30T10:00:00+06:00',
            link: '/applications/a1',
          },
        ],
      }),
    )
    expect(await screen.findByRole('link', { name: 'DRC-2026-000007' })).toHaveAttribute(
      'href',
      '/applications/a1',
    )
    // the status is words, never the stored code (found by the manual walk)
    expect(screen.queryByText('COLLECTED')).toBeNull()
  })

  it('hides the issue button without the permission', async () => {
    as(['page.drivers'])
    open(driver())
    await screen.findByRole('region', { name: 'চালক পরিচয়পত্র' })
    expect(screen.queryByRole('button', { name: 'কার্ড ইস্যু করুন' })).toBeNull()
  })

  it('re-issue needs a reason and a status, and shows the card history', async () => {
    as(['page.drivers', 'driver.issue_card'])
    open(
      driver({
        card: {
          card_no: 'DRV-1',
          status: 'ACTIVE',
          issued_on: '2026-11-10',
          can_reissue: true,
          history: [
            {
              version: 2,
              card_no: 'DRV-1',
              issued_on: '2026-11-10',
              status: 'ACTIVE',
              status_reason: '',
            },
            {
              version: 1,
              card_no: 'DRV-1',
              issued_on: '2026-11-01',
              status: 'LOST',
              status_reason: 'হারিয়েছে',
            },
          ],
        },
      }),
      { 'POST /person/drivers/p-drv/issue-card/': { version: 3 } },
    )
    const history = await screen.findByRole('list', { name: 'কার্ডের ইতিহাস' })
    expect(history).toHaveTextContent('হারিয়েছে')
    await userEvent.click(screen.getByRole('button', { name: 'কার্ড পুনরায় ইস্যু' }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'কার্ড পুনরায় ইস্যু' })
    expect(confirm).toBeDisabled()
    await userEvent.click(within(dialog).getByRole('radio', { name: 'বাতিল' }))
    await userEvent.type(within(dialog).getByRole('textbox'), 'ছিঁড়ে গেছে')
    await userEvent.click(confirm)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/person/drivers/p-drv/issue-card/',
        expect.objectContaining({ body: { reason: 'ছিঁড়ে গেছে', previous_status: 'REVOKED' } }),
      ),
    )
  })

  it('opens the card PDF from the short-lived link', async () => {
    const opened = vi.spyOn(window, 'open').mockReturnValue(null)
    open(
      driver({
        card: {
          card_no: 'DRV-1',
          status: 'ACTIVE',
          issued_on: '2026-11-10',
          can_reissue: true,
          history: [],
        },
      }),
      { 'GET /person/drivers/p-drv/card-pdf/': { url: 'https://files.test/c.pdf', version: 1 } },
    )
    await userEvent.click(await screen.findByRole('button', { name: 'কার্ডের পিডিএফ খুলুন' }))
    await waitFor(() =>
      expect(opened).toHaveBeenCalledWith('https://files.test/c.pdf', '_blank', 'noopener'),
    )
  })

  it('shows the owner-driver link and the hidden vehicle count', async () => {
    open(
      driver({
        hidden_vehicle_count: 1,
      }),
    )
    expect(await screen.findByRole('link', { name: 'মালিক-চালক' })).toHaveAttribute(
      'href',
      '/owners/p-drv',
    )
    expect(screen.getByTestId('hidden-vehicles')).toHaveTextContent('+১টি অন্য অঞ্চলে')
  })
})

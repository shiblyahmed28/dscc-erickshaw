import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { WardsSection } from './WardsSection'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))
vi.mock('@/shared/map/BaseMap', () => ({
  BaseMap: ({ children }: { children?: unknown }) => (
    <div data-testid="map">{children as never}</div>
  ),
}))
vi.mock('@/shared/map/GeoJsonLayer', () => ({
  GeoJsonLayer: ({ highlighted }: { highlighted?: ReadonlySet<string> }) => (
    <i data-testid="layer" data-highlighted={[...(highlighted ?? [])].join(',')} />
  ),
}))

const ZONES = [
  {
    id: 'z3',
    code: 'Z3',
    area_code_bn: 'গ',
    name_bn: 'পূর্ব',
    name_en: 'East',
    colour_hex: '#7B4BC4',
  },
  {
    id: 'z4',
    code: 'Z4',
    area_code_bn: 'ঘ',
    name_bn: 'দক্ষিণ-পূর্ব',
    name_en: 'South-east',
    colour_hex: '#0B7A7A',
  },
]
const ward = (n: number, zone: string) => ({
  id: `w${n}`,
  number: n,
  name_bn: `ওয়ার্ড ${n}`,
  name_en: `Ward ${n}`,
  admin_zone: null,
  op_zone: zone === 'Z3' ? 'z3' : 'z4',
  op_zone_code: zone,
  boundary_source: 'DSCC_MAP_TRACED',
  assignment_source: n === 50 ? 'MANUAL' : 'MAP_JUDGEMENT',
  is_active: true,
})
const WARDS = [ward(40, 'Z4'), ward(41, 'Z4'), ward(42, 'Z4'), ward(50, 'Z3')]
const posts = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'POST')

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (url === '/geo/wards/' && !init?.method) return Promise.resolve(WARDS)
    if (url === '/geo/op-zones/') return Promise.resolve(ZONES)
    if (url === '/geo/admin-zones/') return Promise.resolve([])
    if (url === '/geo/wards/geojson/')
      return Promise.resolve({ type: 'FeatureCollection', features: [] })
    if (url === '/geo/wards/assign/') return Promise.resolve({ moved: [40, 41, 42] })
    return Promise.resolve({})
  })
  mocks.me = {
    data: {
      permissions: ['settings.geo_manage'],
      scopes: {},
      all_scope_codes: ['settings.geo_manage'],
    },
    isError: false,
  }
})

describe('WardsSection', () => {
  it('shows how each ward got its colour zone and where its shape comes from', async () => {
    renderWithProviders(<WardsSection />)
    expect(await screen.findByText('ওয়ার্ড 40')).toBeInTheDocument()
    expect(screen.getAllByText('মানচিত্র দেখে অনুমান: নিশ্চিত করুন')).toHaveLength(3)
    expect(screen.getByText('মাস্টার সেটিংসে নির্ধারিত')).toBeInTheDocument()
    expect(screen.getAllByText('ডিএসসিসি মানচিত্র থেকে অঙ্কিত')).toHaveLength(4)
  })

  it('lists the wards and filters by zone', async () => {
    renderWithProviders(<WardsSection />)
    expect(await screen.findByText('ওয়ার্ড 40')).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('অঞ্চল দেখুন'), 'Z3')
    expect(screen.queryByText('ওয়ার্ড 40')).toBeNull()
    expect(screen.getByText('ওয়ার্ড 50')).toBeInTheDocument()
  })

  it('moves the selected wards through the bulk dialog and highlights them on the map', async () => {
    renderWithProviders(<WardsSection />)
    await userEvent.click(await screen.findByRole('checkbox', { name: 'ওয়ার্ড ওয়ার্ড 40 বাছাই' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'ওয়ার্ড ওয়ার্ড 41 বাছাই' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'ওয়ার্ড ওয়ার্ড 42 বাছাই' }))
    expect(screen.getByText('৩টি বাছাই')).toBeInTheDocument()
    expect(screen.getByTestId('layer').dataset.highlighted).toBe('w40,w41,w42')

    await userEvent.click(screen.getByRole('button', { name: 'অঞ্চলে সরান…' }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'সরান' })
    expect(confirm).toBeDisabled() // no target zone yet
    await userEvent.selectOptions(within(dialog).getByLabelText('নতুন অঞ্চল'), 'z3')
    await userEvent.click(confirm)
    await waitFor(() => expect(posts()).toHaveLength(1))
    expect(posts()[0]).toEqual([
      '/geo/wards/assign/',
      { method: 'POST', body: { zone: 'z3', wards: ['w40', 'w41', 'w42'] } },
    ])
  })

  it('selects everything shown at once', async () => {
    renderWithProviders(<WardsSection />)
    await userEvent.click(await screen.findByRole('checkbox', { name: 'দেখানো সব বাছাই' }))
    expect(screen.getByText('৪টি বাছাই')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: 'দেখানো সব বাছাই' }))
    expect(screen.queryByText('৪টি বাছাই')).toBeNull()
  })

  it('has no move button without geography management rights', async () => {
    mocks.me = {
      data: { permissions: ['page.settings'], scopes: {}, all_scope_codes: [] },
      isError: false,
    }
    renderWithProviders(<WardsSection />)
    await screen.findByText('ওয়ার্ড 40')
    expect(screen.queryByRole('button', { name: 'অঞ্চলে সরান…' })).toBeNull()
  })
})

import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { PlaceForm } from './PlaceForm'
import type { Place } from '../types'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))
// the Leaflet click is replaced by a button that "clicks" a known spot; the form logic is under test
vi.mock('@/shared/map/LocationPicker', () => ({
  LocationPicker: ({
    value,
    onChange,
    children,
  }: {
    value: { lon: number; lat: number } | null
    onChange: (p: { lon: number; lat: number }) => void
    children?: React.ReactNode
  }) => (
    <div>
      <button type="button" onClick={() => onChange({ lon: 0.5, lat: 0.5 })}>
        click inside ward 7
      </button>
      <button type="button" onClick={() => onChange({ lon: 5, lat: 5 })}>
        click outside
      </button>
      <output data-testid="pin">{value ? `${value.lon},${value.lat}` : ''}</output>
      {children}
    </div>
  ),
}))
vi.mock('@/shared/map/GeoJsonLayer', () => ({ GeoJsonLayer: () => null }))

const square = [
  [
    [0, 0],
    [1, 0],
    [1, 1],
    [0, 1],
    [0, 0],
  ],
]
const WARDS_GEO = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      id: 'w7',
      properties: { number: 7 },
      geometry: { type: 'Polygon', coordinates: square },
    },
  ],
}
const WARDS = [
  { id: 'w7', number: 7, name_bn: 'ওয়ার্ড ৭', name_en: 'Ward 7' },
  { id: 'w9', number: 9, name_bn: 'ওয়ার্ড ৯', name_en: 'Ward 9' },
]

function setup(kind: 'garage' | 'charging_point' = 'garage') {
  mocks.me = {
    data: {
      permissions: ['garage.manage'],
      scopes: {},
      all_scope_codes: [],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url === '/geo/wards/geojson/') return Promise.resolve(WARDS_GEO)
    if (url === '/geo/wards/') return Promise.resolve(WARDS)
    return Promise.resolve([])
  })
  const onSubmit = vi.fn()
  renderWithProviders(
    <PlaceForm
      kind={kind}
      submitting={false}
      error={null}
      onSubmit={onSubmit}
      onCancel={() => undefined}
    />,
  )
  return onSubmit
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('PlaceForm', () => {
  it('a map click sets the coordinates and shows the detected ward', async () => {
    setup()
    await userEvent.click(screen.getByRole('button', { name: 'click inside ward 7' }))
    expect(screen.getByTestId('pin')).toHaveTextContent('0.5,0.5')
    expect(screen.getByLabelText('দ্রাঘিমাংশ')).toHaveValue(0.5)
    expect(await screen.findByText('পিন থেকে ওয়ার্ড ৭ শনাক্ত হয়েছে')).toBeInTheDocument()
  })

  it('outside every ward it asks for a ward to be chosen', async () => {
    setup()
    await userEvent.click(screen.getByRole('button', { name: 'click outside' }))
    expect(await screen.findByText('এখানে কোনো ওয়ার্ড নেই: একটি বেছে নিন')).toBeInTheDocument()
  })

  it('needs both names and a pin, then sends the detected ward implicitly (no ward field)', async () => {
    const onSubmit = setup()
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    expect(screen.getAllByText('এই ঘরটি পূরণ করতে হবে।').length).toBeGreaterThanOrEqual(2)
    expect(onSubmit).not.toHaveBeenCalled()
    await userEvent.type(screen.getByLabelText('নাম (বাংলা)'), 'গ্যারেজ')
    await userEvent.type(screen.getByLabelText('নাম (ইংরেজি)'), 'Garage')
    await userEvent.click(screen.getByRole('button', { name: 'click inside ward 7' }))
    await userEvent.click(screen.getByLabelText('চার্জিং আছে'))
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    const body = onSubmit.mock.calls[0]?.[0]
    expect(body).toMatchObject({
      name_bn: 'গ্যারেজ',
      name_en: 'Garage',
      lon: 0.5,
      lat: 0.5,
      has_charging: true,
      owner_person: null,
    })
    expect(body).not.toHaveProperty('ward')
  })

  it('choosing another ward needs a reason and is sent with it', async () => {
    const onSubmit = setup()
    await userEvent.type(screen.getByLabelText('নাম (বাংলা)'), 'গ')
    await userEvent.type(screen.getByLabelText('নাম (ইংরেজি)'), 'G')
    await userEvent.click(screen.getByRole('button', { name: 'click inside ward 7' }))
    await userEvent.click(screen.getByLabelText('অন্য ওয়ার্ড বাছুন'))
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    expect(onSubmit).not.toHaveBeenCalled() // ward and reason missing
    await screen.findByRole('option', { name: /ওয়ার্ড ৯/ })
    await userEvent.selectOptions(screen.getByLabelText('ওয়ার্ড'), 'w9')
    await userEvent.type(screen.getByLabelText('অন্য ওয়ার্ড বাছার কারণ'), 'Gate on the other road')
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    expect(onSubmit.mock.calls[0]?.[0]).toMatchObject({
      ward: 'w9',
      ward_override_reason: 'Gate on the other road',
    })
  })

  it('outside every ward, choosing a ward needs no reason', async () => {
    const onSubmit = setup()
    await userEvent.type(screen.getByLabelText('নাম (বাংলা)'), 'গ')
    await userEvent.type(screen.getByLabelText('নাম (ইংরেজি)'), 'G')
    await userEvent.click(screen.getByRole('button', { name: 'click outside' }))
    await userEvent.click(screen.getByLabelText('অন্য ওয়ার্ড বাছুন'))
    await screen.findByRole('option', { name: /ওয়ার্ড ৯/ })
    await userEvent.selectOptions(screen.getByLabelText('ওয়ার্ড'), 'w9')
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    expect(onSubmit.mock.calls[0]?.[0]).toMatchObject({ ward: 'w9', ward_override_reason: '' })
  })

  it('charging points show licence and operator instead of the garage fields', () => {
    setup('charging_point')
    expect(screen.getByLabelText('লাইসেন্স নং')).toBeInTheDocument()
    expect(screen.getByLabelText('পরিচালক')).toBeInTheDocument()
    expect(screen.queryByLabelText('চার্জিং আছে')).toBeNull()
  })

  it('a garage shows its licence read-only and never sends it (X7.3)', async () => {
    const onSubmit = setup()
    await userEvent.type(screen.getByLabelText('নাম (বাংলা)'), 'গ্যারেজ')
    await userEvent.type(screen.getByLabelText('নাম (ইংরেজি)'), 'Garage')
    await userEvent.click(screen.getByRole('button', { name: 'click inside ward 7' }))
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    const body = onSubmit.mock.calls[0]?.[0] as Record<string, unknown>
    // the licence columns are the mirror of the licence — the server owns them
    expect(body).not.toHaveProperty('licence_no')
    expect(body).not.toHaveProperty('licence_valid_to')
    expect(body).not.toHaveProperty('charging_licence_no')
  })
})

describe('PlaceForm editing (X1.2)', () => {
  const place = {
    id: 'g1',
    name_bn: 'গ্যারেজ',
    name_en: 'Garage',
    ward: 'w9',
    lon: 0.5,
    lat: 0.5,
    capacity: 3,
  } as unknown as Place

  function edit(extra: { hideOwner?: boolean } = {}) {
    mocks.apiFetch.mockResolvedValue([])
    const onSubmit = vi.fn()
    renderWithProviders(
      <PlaceForm
        kind="garage"
        initial={place}
        wardsGeo={WARDS_GEO as never}
        submitting={false}
        error={null}
        onSubmit={onSubmit}
        onCancel={() => undefined}
        {...extra}
      />,
    )
    return onSubmit
  }

  const save = () => userEvent.click(screen.getByRole('button', { name: /সংরক্ষণ|Save/ }))

  it('does not send the pin when it did not move, so a chosen ward stays', async () => {
    const onSubmit = edit()
    await save()
    const body = onSubmit.mock.calls[0]?.[0] as Record<string, unknown>
    expect(body).not.toHaveProperty('lon')
    expect(body).not.toHaveProperty('lat')
    expect(body).not.toHaveProperty('ward')
  })

  it('sends a moved pin, and no owner field where there is no owner picker', async () => {
    const onSubmit = edit({ hideOwner: true })
    await userEvent.click(screen.getByRole('button', { name: 'click outside' }))
    await save()
    const body = onSubmit.mock.calls[0]?.[0] as Record<string, unknown>
    expect(body).toMatchObject({ lon: 5, lat: 5 })
    expect(body).not.toHaveProperty('owner_person')
  })
})

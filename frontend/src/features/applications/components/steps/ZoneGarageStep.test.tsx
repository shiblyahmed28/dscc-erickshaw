import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import applications from '@/locales/bn/applications.json'
import { renderWithProviders } from '@/test/utils'
import { makeDraft } from '../../fixtures'
import { ZoneGarageStep } from './ZoneGarageStep'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/map/BaseMap', () => ({ BaseMap: () => <div data-testid="map" /> }))
vi.mock('@/features/garages/components/PlacesLayer', () => ({ PlacesLayer: () => null }))

const garage = (over: Record<string, unknown>) => ({
  id: 'g1',
  garage_no: 'GAR-1',
  name_bn: 'গ্যারেজ এক',
  name_en: 'Garage One',
  ward_number: 3,
  op_zone_code: 'Z1',
  colour_hex: '#00aa00',
  lon: 90.4,
  lat: 23.7,
  has_charging: false,
  capacity: 5,
  free_places: 2,
  status: 'APPROVED',
  ...over,
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((url: string) =>
    Promise.resolve(
      url.includes('garages')
        ? [garage({}), garage({ id: 'g2', garage_no: 'GAR-2', capacity: 0, free_places: null })]
        : [],
    ),
  )
})

describe('ZoneGarageStep (X2.2)', () => {
  it('lists approved garages with their free places and cannot add a new one', async () => {
    const onChange = vi.fn()
    renderWithProviders(
      <ZoneGarageStep
        draft={makeDraft()}
        value={{}}
        info={undefined}
        saving={false}
        onChange={onChange}
      />,
    )
    const free = await screen.findByTestId('garage-free-g1')
    expect(free).toHaveTextContent('২টি ফাঁকা জায়গা')
    expect(free).toHaveTextContent(applications.zone.garageStatus.APPROVED) // an officer sees the status, in words
    expect(screen.getByTestId('garage-free-g2')).toHaveTextContent(applications.zone.noLimit)
    expect(screen.queryByRole('button', { name: /নতুন গ্যারেজ/ })).toBeNull()
    const row = free.closest('li') as HTMLElement
    await userEvent.click(within(row).getByRole('button', { name: applications.zone.useGarage }))
    expect(onChange).toHaveBeenCalledWith(
      { garage: { mode: 'existing', garage_id: 'g1' } },
      { save: true },
    )
  })

  it('says which zone the plate gets when the garage is in another zone (B-126)', () => {
    const step = (plate_zone?: Record<string, string>) => (
      <ZoneGarageStep
        draft={makeDraft()}
        value={{ zone_from_address: true, op_zone_id: 'z1', plate_zone }}
        info={undefined}
        saving={false}
        onChange={vi.fn()}
      />
    )
    const { unmount } = renderWithProviders(step())
    expect(screen.queryByRole('note')).toBeNull()
    unmount()
    renderWithProviders(step({ code: 'Z2', name_bn: 'সবুজ অঞ্চল', name_en: 'Green zone' }))
    expect(screen.getByRole('note')).toHaveTextContent('Z2 · সবুজ অঞ্চল')
  })
})

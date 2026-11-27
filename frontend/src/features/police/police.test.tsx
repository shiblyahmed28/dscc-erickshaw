import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import en from '@/locales/en/police.json'
import bn from '@/locales/bn/police.json'
import { renderWithProviders } from '@/test/utils'
import { BookingPanel } from './components/BookingPanel'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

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

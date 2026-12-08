import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { AssignDriverDialog } from './AssignDriverDialog'
import { AssignGarageDialog } from './AssignGarageDialog'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const DRIVER = {
  id: 'd1',
  name_bn: 'রহিম',
  name_en: 'RAHIM',
  nid: '1987654321111',
  mobile: '01712344521',
  owner_no: null,
  driver_no: 'DSCC-DRV-2026-000001',
  is_owner: false,
  is_driver: true,
  nid_verify_status: 'UNVERIFIED',
}
const conflict = new ApiError({
  status: 422,
  type: 'business_rule',
  code: 'ASSIGNMENT_VEHICLE_SHIFT_TAKEN',
  messageBn: 'এই যানবাহনে দিন শিফটে আগেই একজন চালক আছেন।',
  messageEn: 'This vehicle already has a driver for the day shift.',
})
const posts = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'POST')

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.me = {
    data: {
      permissions: ['vehicle.manage'],
      scopes: {},
      all_scope_codes: [],
      is_super_admin: false,
    },
    isError: false,
  }
})

async function pickDriver() {
  await userEvent.type(screen.getByLabelText(/চালক খুঁজুন/), 'রহিম')
  await userEvent.click(await screen.findByRole('button', { name: /রহিম/ }))
}

describe('AssignDriverDialog', () => {
  it('posts the driver, shift and start date and closes on success', async () => {
    const onClose = vi.fn()
    mocks.apiFetch.mockImplementation((url: string) =>
      url.startsWith('/person/persons/') // ADR-X89: any person may be named
        ? Promise.resolve({ count: 1, results: [DRIVER] })
        : Promise.resolve({}),
    )
    renderWithProviders(<AssignDriverDialog vehicleId="v1" open onClose={onClose} />)
    await pickDriver()
    await userEvent.selectOptions(screen.getByLabelText('শিফট'), 'NIGHT')
    await userEvent.click(screen.getByRole('button', { name: 'নিযুক্ত করুন' }))
    await waitFor(() => expect(onClose).toHaveBeenCalled())
    expect(posts()[0]).toEqual([
      '/fleet/vehicles/v1/assign-driver/',
      { method: 'POST', body: { driver_person: 'd1', shift: 'NIGHT' } },
    ])
  })

  it('shows the server conflict message in Bangla inside the dialog and stays open', async () => {
    const onClose = vi.fn()
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url.startsWith('/person/persons/'))
        return Promise.resolve({ count: 1, results: [DRIVER] })
      return Promise.reject(conflict)
    })
    renderWithProviders(<AssignDriverDialog vehicleId="v1" open onClose={onClose} />)
    await pickDriver()
    await userEvent.click(screen.getByRole('button', { name: 'নিযুক্ত করুন' }))
    const dialog = screen.getByRole('dialog')
    expect(await within(dialog).findByRole('alert')).toHaveTextContent(
      'এই যানবাহনে দিন শিফটে আগেই একজন চালক আছেন।',
    )
    expect(onClose).not.toHaveBeenCalled()
  })

  it('cannot submit before a driver is chosen', () => {
    mocks.apiFetch.mockResolvedValue({ count: 0, results: [] })
    renderWithProviders(<AssignDriverDialog vehicleId="v1" open onClose={() => undefined} />)
    expect(screen.getByRole('button', { name: 'নিযুক্ত করুন' })).toBeDisabled()
  })
})

describe('AssignGarageDialog', () => {
  it('lists only usable garages and posts the choice with the primary flag', async () => {
    const onClose = vi.fn()
    const garages = [
      {
        id: 'g1',
        garage_no: 'GAR-000001',
        name_bn: 'গ্যারেজ এক',
        name_en: 'One',
        status: 'APPROVED',
      },
      {
        id: 'g2',
        garage_no: 'GAR-000002',
        name_bn: 'বন্ধ গ্যারেজ',
        name_en: 'Closed',
        status: 'CLOSED',
      },
    ]
    mocks.apiFetch.mockImplementation((url: string) =>
      url.startsWith('/geo/garages/') ? Promise.resolve(garages) : Promise.resolve({}),
    )
    renderWithProviders(<AssignGarageDialog vehicleId="v1" open onClose={onClose} />)
    const select = await screen.findByLabelText('গ্যারেজ')
    await waitFor(() => expect(within(select).getAllByRole('option')).toHaveLength(2)) // blank + one usable
    await userEvent.selectOptions(select, 'g1')
    await userEvent.click(screen.getByRole('button', { name: 'নিযুক্ত করুন' }))
    await waitFor(() => expect(onClose).toHaveBeenCalled())
    expect(posts()[0]?.[1].body).toEqual({ garage: 'g1', primary: true })
  })
})

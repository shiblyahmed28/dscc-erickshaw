import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import OwnersPage from '@/features/owners/pages/OwnersPage'
import DriversPage from '@/features/drivers/pages/DriversPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const ROW = {
  id: 'p-1',
  name_bn: 'করিম আলী',
  name_en: 'KARIM ALI',
  nid: '1987654324567',
  mobile: '01712344521',
  owner_no: 'OWN-2026-000001',
  driver_no: 'DSCC-DRV-2026-000001',
  is_owner: true,
  is_driver: true,
  present_ward: null,
  present_ward_number: 7,
  nid_verify_status: 'UNVERIFIED',
  blood_group: 'O+',
  training_status: 'COMPLETED',
  card_status: 'NOT_ISSUED',
}

function setup(page: 'owners' | 'drivers', perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: [], is_super_admin: false },
    isError: false,
  }
  mocks.apiFetch.mockResolvedValue({ count: 1, next: null, previous: null, results: [ROW] })
  return renderWithProviders(page === 'owners' ? <OwnersPage /> : <DriversPage />)
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('Owners and Drivers lists', () => {
  it('owners: full NID and mobile, owner number, ward, status, and the person link', async () => {
    setup('owners', ['page.owners', 'person.create'])
    const table = await screen.findByRole('table', { name: 'মালিক প্রোফাইল' })
    expect(within(table).getByRole('link', { name: 'করিম আলী' })).toHaveAttribute(
      'href',
      '/owners/p-1',
    )
    expect(within(table).getByText('১৯৮৭৬৫৪৩২৪৫৬৭')).toBeInTheDocument()
    expect(within(table).getByText('০১৭১২৩৪৪৫২১')).toBeInTheDocument()
    expect(within(table).getByText('OWN-২০২৬-০০০০০১')).toBeInTheDocument()
    expect(within(table).getByText('ওয়ার্ড ৭')).toBeInTheDocument()
    expect(within(table).getByText('যাচাই হয়নি')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'ব্যক্তি যোগ করুন' })).toHaveAttribute(
      'href',
      '/persons/new',
    )
    expect(mocks.apiFetch.mock.calls[0]?.[0]).toMatch(/^\/person\/owners\/\?/)
  })

  it('drivers: driver number, training and card columns', async () => {
    setup('drivers', ['page.drivers', 'person.create'])
    const table = await screen.findByRole('table', { name: 'চালক প্রোফাইল' })
    expect(within(table).getByText('DSCC-DRV-২০২৬-০০০০০১')).toBeInTheDocument()
    expect(within(table).getByText('সম্পন্ন')).toBeInTheDocument()
    expect(within(table).getByText('ইস্যু হয়নি')).toBeInTheDocument()
    // a driver profile comes from a driving licence application, never from this button
    expect(screen.queryByRole('link', { name: 'ব্যক্তি যোগ করুন' })).toBeNull()
  })

  it('searching sends the text and the status filter, never as an NID lookup', async () => {
    setup('owners', ['page.owners'])
    await screen.findByRole('table')
    await userEvent.type(screen.getByLabelText(/নাম, মালিক নং/), 'করিম')
    await userEvent.selectOptions(screen.getByLabelText('এনআইডি যাচাই'), 'FAILED')
    await userEvent.click(screen.getByRole('button', { name: 'খুঁজুন' }))
    const last = String(mocks.apiFetch.mock.calls.at(-1)?.[0])
    expect(last).toContain('q=%E0%A6%95%E0%A6%B0%E0%A6%BF%E0%A6%AE')
    expect(last).toContain('verify_status=FAILED')
  })
})

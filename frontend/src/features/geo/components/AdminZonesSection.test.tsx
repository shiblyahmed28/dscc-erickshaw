import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { AdminZonesSection } from './AdminZonesSection'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const ZONES = [
  {
    id: 'a1',
    number: 1,
    name_bn: 'প্রশাসনিক অঞ্চল ১ (নমুনা)',
    name_en: 'Admin 1 (sample)',
    boundary_source: 'SAMPLE',
    is_active: true,
  },
  {
    id: 'a2',
    number: 2,
    name_bn: 'বন্ধ অঞ্চল',
    name_en: 'Off',
    boundary_source: 'OFFICIAL',
    is_active: false,
  },
]
const writes = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method)

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (url === '/geo/admin-zones/' && !init?.method) return Promise.resolve(ZONES)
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

describe('AdminZonesSection', () => {
  it('lists the zones with the sample badge and the inactive chip', async () => {
    renderWithProviders(<AdminZonesSection />)
    expect(await screen.findByText('প্রশাসনিক অঞ্চল ১ (নমুনা)')).toBeInTheDocument()
    expect(screen.getByText('নমুনা')).toBeInTheDocument()
    expect(screen.getByText('বন্ধ')).toBeInTheDocument()
  })

  it('creates a zone with number and both names', async () => {
    renderWithProviders(<AdminZonesSection />)
    await userEvent.click(await screen.findByRole('button', { name: 'নতুন প্রশাসনিক অঞ্চল' }))
    const dialog = await screen.findByRole('dialog')
    const save = within(dialog).getByRole('button', { name: 'সংরক্ষণ' })
    expect(save).toBeDisabled() // a number is required
    await userEvent.type(within(dialog).getByLabelText('নং'), '9')
    await userEvent.type(within(dialog).getByLabelText('নাম (বাংলা)'), 'নবম')
    await userEvent.type(within(dialog).getByLabelText('নাম (ইংরেজি)'), 'Ninth')
    await userEvent.click(save)
    await waitFor(() => expect(writes()).toHaveLength(1))
    expect(writes()[0]).toEqual([
      '/geo/admin-zones/',
      { method: 'POST', body: { number: 9, name_bn: 'নবম', name_en: 'Ninth', is_active: true } },
    ])
  })

  it('shows the server message when the number already exists', async () => {
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) => {
      if (init?.method)
        return Promise.reject(
          new ApiError({
            status: 409,
            type: 'conflict',
            code: 'CODE_EXISTS',
            messageBn: 'এই কোডটি ইতিমধ্যে আছে।',
            messageEn: 'exists',
          }),
        )
      return Promise.resolve(ZONES)
    })
    renderWithProviders(<AdminZonesSection />)
    await userEvent.click(await screen.findByText('প্রশাসনিক অঞ্চল ১ (নমুনা)'))
    await userEvent.click(
      within(await screen.findByRole('dialog')).getByRole('button', { name: 'সংরক্ষণ' }),
    )
    expect(await screen.findByText('এই কোডটি ইতিমধ্যে আছে।')).toBeInTheDocument()
  })

  it('has no create button without geography management rights', async () => {
    mocks.me = {
      data: { permissions: ['page.settings'], scopes: {}, all_scope_codes: [] },
      isError: false,
    }
    renderWithProviders(<AdminZonesSection />)
    await screen.findByText('প্রশাসনিক অঞ্চল ১ (নমুনা)')
    expect(screen.queryByRole('button', { name: 'নতুন প্রশাসনিক অঞ্চল' })).toBeNull()
  })
})

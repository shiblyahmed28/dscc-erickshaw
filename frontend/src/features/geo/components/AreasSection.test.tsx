import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { AreasSection } from './AreasSection'
import { UnlistedAreasSection } from './UnlistedAreasSection'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({
  apiFetch: mocks.apiFetch,
  apiUrl: (p: string) => p,
  getAuthToken: () => Promise.resolve(null),
}))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const ZONES = [
  {
    id: 'z1',
    code: 'Z1',
    area_code_bn: 'ক',
    name_bn: 'বেগুনি অঞ্চল',
    name_en: 'Purple zone',
    colour_hex: '#8E3C97',
  },
  {
    id: 'z2',
    code: 'Z2',
    area_code_bn: 'খ',
    name_bn: 'সবুজ অঞ্চল',
    name_en: 'Green zone',
    colour_hex: '#2F7D32',
  },
]
const WARDS = [{ id: 'w15', number: 15, name_bn: 'ওয়ার্ড ১৫', name_en: 'Ward 15' }]
const area = (over: Record<string, unknown>) => ({
  id: 'a1',
  ward: 'w15',
  ward_number: 15,
  name_en: 'Azimpur',
  name_bn: 'আজিমপুর',
  aliases: [],
  op_zone_override: null,
  effective_op_zone: 'z1',
  effective_op_zone_code: 'Z1',
  zone_is_override: false,
  source: 'MANUAL',
  is_active: true,
  ...over,
})
const calls = (method: string) => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === method)
/** The request body of the n-th call with this method. */
const bodyOf = (method: string, n: number) => calls(method)[n]?.[1]?.body

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (url === '/geo/wards/') return Promise.resolve(WARDS)
    if (url === '/geo/op-zones/') return Promise.resolve(ZONES)
    if (url.startsWith('/geo/areas/?'))
      return Promise.resolve([area({}), area({ id: 'a2', name_en: 'Lalbagh', name_bn: '' })])
    if (url === '/geo/wards/w15/areas/text/') return Promise.resolve({ text: 'Azimpur | আজিমপুর' })
    if (url === '/geo/wards/w15/areas/bulk-text/')
      return Promise.resolve({
        applied: false,
        added: [{ name_en: 'New Area', name_bn: '' }],
        renamed: [],
        reactivated: [],
        deactivated: [{ name_en: 'Lalbagh', name_bn: '' }],
        unchanged: 1,
        duplicate_lines: [],
        invalid_lines: [],
      })
    if (url === '/geo/areas/batches/') return Promise.resolve([])
    if (init?.method === 'PATCH') return Promise.resolve(area({}))
    return Promise.resolve([])
  })
  mocks.me = {
    data: { permissions: ['geo.area_manage'], scopes: {}, all_scope_codes: ['geo.area_manage'] },
    isError: false,
  }
})

describe('AreasSection', () => {
  it('lists areas and searches by what is typed', async () => {
    renderWithProviders(<AreasSection />)
    expect(await screen.findByText('Azimpur')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(/খুঁজুন/), 'azi')
    await waitFor(() =>
      expect(mocks.apiFetch.mock.calls.some((c) => String(c[0]).includes('q=azi'))).toBe(true),
    )
  })

  it('overrides the colour zone of an area', async () => {
    renderWithProviders(<AreasSection />)
    const select = await screen.findByLabelText('Azimpur-এর রঙিন অঞ্চল')
    await userEvent.selectOptions(select, 'z2')
    await waitFor(() => expect(calls('PATCH')).toHaveLength(1))
    expect(calls('PATCH')[0]).toEqual([
      '/geo/areas/a1/',
      { method: 'PATCH', body: { op_zone_override_id: 'z2' } },
    ])
  })

  it('hides the editing buttons from users who cannot manage areas', async () => {
    mocks.me = {
      data: { permissions: ['page.settings'], scopes: {}, all_scope_codes: ['page.settings'] },
      isError: false,
    }
    renderWithProviders(<AreasSection />)
    await screen.findByText('Azimpur')
    expect(screen.queryByRole('button', { name: 'ওয়ার্ডের তালিকা সম্পাদনা' })).toBeNull()
    expect(screen.queryByLabelText('Azimpur-এর রঙিন অঞ্চল')).toBeNull()
  })

  it('shows the diff before applying the ward text box', async () => {
    renderWithProviders(<AreasSection />)
    await screen.findByText('Azimpur')
    await userEvent.selectOptions(screen.getByLabelText('ওয়ার্ড'), 'w15')
    await userEvent.click(screen.getByRole('button', { name: 'ওয়ার্ডের তালিকা সম্পাদনা' }))
    const dialog = await screen.findByRole('dialog')
    const applyButton = within(dialog).getByRole('button', { name: 'পরিবর্তন সংরক্ষণ' })
    expect(applyButton).toBeDisabled() // nothing previewed yet
    await userEvent.type(within(dialog).getByRole('textbox'), '{enter}New Area')
    await userEvent.click(within(dialog).getByRole('button', { name: 'পরিবর্তন দেখান' }))
    expect(await within(dialog).findByText('New Area')).toBeInTheDocument()
    expect(within(dialog).getByText('Lalbagh')).toBeInTheDocument()
    expect(bodyOf('POST', 0).apply).toBe(false)
    await userEvent.click(within(dialog).getByRole('button', { name: 'পরিবর্তন সংরক্ষণ' }))
    await waitFor(() => expect(calls('POST')).toHaveLength(2))
    expect(bodyOf('POST', 1).apply).toBe(true)
  })

  it('runs the import dry run and only then allows applying', async () => {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url === '/geo/areas/import/')
        return Promise.resolve({ rows: 2, create: 1, update: 1, errors: [], batch_id: null })
      if (url === '/geo/areas/batches/') return Promise.resolve([])
      if (url === '/geo/wards/') return Promise.resolve(WARDS)
      if (url === '/geo/op-zones/') return Promise.resolve(ZONES)
      return Promise.resolve(init?.method ? {} : [])
    })
    renderWithProviders(<AreasSection />)
    await userEvent.click(await screen.findByRole('button', { name: 'Excel থেকে আমদানি' }))
    const dialog = await screen.findByRole('dialog')
    const apply = within(dialog).getByRole('button', { name: 'আমদানি প্রয়োগ' })
    expect(apply).toBeDisabled()
    const file = new File(['x'], 'areas.xlsx')
    await userEvent.upload(within(dialog).getByLabelText('ফাইল'), file)
    await userEvent.click(within(dialog).getByRole('button', { name: 'ডুই-রান' }))
    expect(await within(dialog).findByText(/২টি সারি/)).toBeInTheDocument()
    expect(apply).toBeEnabled()
    const form = bodyOf('POST', 0) as FormData
    expect(form.get('dry_run')).toBe('true')
  })
})

describe('UnlistedAreasSection', () => {
  it('adds an unlisted text to the ward list and can dismiss another', async () => {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url.startsWith('/geo/areas/unlisted/?'))
        return Promise.resolve([
          {
            id: 'u1',
            ward: 'w15',
            ward_number: 15,
            text: 'New Basti',
            source_ref: 'APP-1',
            status: 'PENDING',
            area: null,
          },
        ])
      if (url === '/geo/wards/') return Promise.resolve(WARDS)
      return Promise.resolve(init?.method ? area({}) : [])
    })
    renderWithProviders(<UnlistedAreasSection />)
    expect(await screen.findByDisplayValue('New Basti')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'ওয়ার্ডের তালিকায় যোগ' }))
    await waitFor(() => expect(calls('POST')).toHaveLength(1))
    expect(calls('POST')[0]).toEqual([
      '/geo/areas/unlisted/u1/add/',
      { method: 'POST', body: { ward: 'w15', name_en: 'New Basti', name_bn: '' } },
    ])
    await userEvent.click(screen.getByRole('button', { name: 'বাদ দিন' }))
    await waitFor(() => expect(calls('POST')).toHaveLength(2))
    expect(calls('POST')[1]?.[0]).toBe('/geo/areas/unlisted/u1/dismiss/')
  })
})

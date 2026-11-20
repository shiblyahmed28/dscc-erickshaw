import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { LayerSection } from './LayerSection'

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
  GeoJsonLayer: ({ data }: { data: { features: unknown[] } }) => (
    <i data-testid="layer" data-count={data.features.length} />
  ),
}))

const ROAD = {
  type: 'LineString',
  coordinates: [
    [90.4, 23.7],
    [90.41, 23.71],
  ],
}
const ROWS = [
  {
    id: 'r1',
    name_bn: 'নমুনা সড়ক',
    name_en: 'Sample road',
    reason: 'EXPRESSWAY',
    boundary_source: 'SAMPLE',
    is_active: true,
  },
  {
    id: 'r2',
    name_bn: 'বন্ধ সড়ক',
    name_en: 'Switched-off road',
    reason: 'DECLARED',
    boundary_source: 'OFFICIAL',
    is_active: false,
  },
]
const patches = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'PATCH')
const posts = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'POST')

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (url === '/geo/restricted-roads/' && !init?.method) return Promise.resolve(ROWS)
    if (url === '/geo/restricted-roads/geojson/')
      return Promise.resolve({ type: 'FeatureCollection', features: [{}] })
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

async function openNew() {
  await userEvent.click(await screen.findByRole('button', { name: 'নতুন' }))
  return screen.findByRole('dialog')
}
const paste = (dialog: HTMLElement, text: string) => {
  const box = within(dialog).getByLabelText('অথবা জিওজেসন পেস্ট করুন')
  return userEvent.click(box).then(() => userEvent.paste(text))
}

describe('LayerSection (restricted roads)', () => {
  it('lists the roads with the sample badge', async () => {
    renderWithProviders(<LayerSection kind="restricted-roads" />)
    expect(await screen.findByText('নমুনা সড়ক')).toBeInTheDocument()
    expect(screen.getByText('নমুনা')).toBeInTheDocument()
  })

  it('reports a wrong shape before anything is sent and previews a good one', async () => {
    renderWithProviders(<LayerSection kind="restricted-roads" />)
    const dialog = await openNew()
    await paste(
      dialog,
      JSON.stringify({
        type: 'Polygon',
        coordinates: [
          [
            [1, 1],
            [2, 2],
            [3, 3],
            [1, 1],
          ],
        ],
      }),
    )
    expect(await within(dialog).findByText('এই স্তরের জন্য আকৃতির ধরন ভুল')).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'সংরক্ষণ' }))
    expect(posts()).toHaveLength(0)

    await userEvent.clear(within(dialog).getByLabelText('অথবা জিওজেসন পেস্ট করুন'))
    await paste(dialog, JSON.stringify(ROAD))
    expect(await within(dialog).findByText(/আকৃতি পড়া হয়েছে/)).toBeInTheDocument()
    expect(screen.getAllByTestId('layer').some((l) => l.getAttribute('data-count') === '1')).toBe(
      true,
    )
  })

  it('sends the name, reason and the uploaded shape; a new road needs a shape', async () => {
    renderWithProviders(<LayerSection kind="restricted-roads" />)
    const dialog = await openNew()
    await userEvent.type(within(dialog).getByLabelText('নাম (বাংলা)'), 'সড়ক')
    await userEvent.type(within(dialog).getByLabelText('নাম (ইংরেজি)'), 'Road')
    await userEvent.click(within(dialog).getByRole('button', { name: 'সংরক্ষণ' }))
    expect(posts()).toHaveLength(0) // no shape yet
    await paste(dialog, JSON.stringify(ROAD))
    await userEvent.click(within(dialog).getByRole('button', { name: 'সংরক্ষণ' }))
    await waitFor(() => expect(posts()).toHaveLength(1))
    expect(posts()[0]?.[0]).toBe('/geo/restricted-roads/')
    expect(posts()[0]?.[1].body).toMatchObject({
      name_en: 'Road',
      reason: 'DECLARED',
      geometry: ROAD,
      make_valid: false,
    })
  })

  it('shows the server message for a shape outside the DSCC area', async () => {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (init?.method === 'POST')
        return Promise.reject(
          new ApiError({
            status: 422,
            type: 'business_rule',
            code: 'GEOMETRY_OUTSIDE_BBOX',
            messageBn: 'জ্যামিতিটি ডিএসসিসি এলাকার বাইরে।',
            messageEn: 'outside',
          }),
        )
      if (url === '/geo/restricted-roads/') return Promise.resolve(ROWS)
      return Promise.resolve({ type: 'FeatureCollection', features: [] })
    })
    renderWithProviders(<LayerSection kind="restricted-roads" />)
    const dialog = await openNew()
    await userEvent.type(within(dialog).getByLabelText('নাম (বাংলা)'), 'ক')
    await paste(dialog, JSON.stringify(ROAD))
    await userEvent.click(within(dialog).getByRole('button', { name: 'সংরক্ষণ' }))
    expect(await within(dialog).findByText('জ্যামিতিটি ডিএসসিসি এলাকার বাইরে।')).toBeInTheDocument()
    expect(within(dialog).queryByLabelText(/স্বয়ংক্রিয়ভাবে ঠিক করুন/)).toBeNull() // only for invalid shapes
  })

  it('offers to repair an invalid shape', async () => {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (init?.method === 'POST')
        return Promise.reject(
          new ApiError({
            status: 422,
            type: 'business_rule',
            code: 'GEOMETRY_INVALID',
            messageBn: 'জ্যামিতিটি বৈধ নয়',
            messageEn: 'invalid',
          }),
        )
      if (url === '/geo/restricted-roads/') return Promise.resolve(ROWS)
      return Promise.resolve({ type: 'FeatureCollection', features: [] })
    })
    renderWithProviders(<LayerSection kind="restricted-roads" />)
    const dialog = await openNew()
    await paste(dialog, JSON.stringify(ROAD))
    await userEvent.click(within(dialog).getByRole('button', { name: 'সংরক্ষণ' }))
    expect(await within(dialog).findByLabelText(/স্বয়ংক্রিয়ভাবে ঠিক করুন/)).toBeInTheDocument()
  })

  it('hides "New" from users who cannot manage geography', async () => {
    mocks.me = {
      data: { permissions: ['page.settings'], scopes: {}, all_scope_codes: [] },
      isError: false,
    }
    renderWithProviders(<LayerSection kind="restricted-roads" />)
    await screen.findByText('নমুনা সড়ক')
    expect(screen.queryByRole('button', { name: 'নতুন' })).toBeNull()
  })

  it('hides switched-off rows by default, marks them when shown, and can switch one on again', async () => {
    renderWithProviders(<LayerSection kind="restricted-roads" />)
    expect(await screen.findByText('নমুনা সড়ক')).toBeInTheDocument()
    expect(screen.queryByText('বন্ধ সড়ক')).toBeNull()
    await userEvent.click(screen.getByLabelText('বন্ধগুলোও দেখান'))
    const row = (await screen.findByText('বন্ধ সড়ক')).closest('tr') as HTMLElement
    expect(within(row).getByText('বন্ধ')).toBeInTheDocument() // the "inactive" chip
    await userEvent.click(row)
    const dialog = await screen.findByRole('dialog')
    const active = within(dialog).getByLabelText('সক্রিয়')
    expect(active).not.toBeChecked()
    await userEvent.click(active)
    await userEvent.click(within(dialog).getByRole('button', { name: 'সংরক্ষণ' }))
    await waitFor(() => expect(patches()).toHaveLength(1))
    expect(patches()[0]?.[0]).toBe('/geo/restricted-roads/r2/')
    expect(patches()[0]?.[1].body).toMatchObject({ is_active: true })
  })
})

import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import type { PhotoView } from '../types'
import { PhotoGrid } from './PhotoGrid'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const photo = (view: PhotoView) => ({
  id: `p-${view}`,
  view,
  file: `f-${view}`,
  taken_at: '2026-11-20T10:00:00Z',
  is_current: true,
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue({ url: 'https://files.example/x.jpg', expires_at: '' })
})

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: [], is_super_admin: false },
    isError: false,
  }
}

describe('PhotoGrid', () => {
  it('shows six labelled slots, a picture for the current ones and "no photo" for the rest', async () => {
    as(['vehicle.manage'])
    renderWithProviders(
      <PhotoGrid
        vehicleId="v1"
        photos={[photo('FRONT'), photo('BACK'), { ...photo('LEFT'), is_current: false }]}
      />,
    )
    const slots = screen.getAllByRole('listitem')
    expect(slots).toHaveLength(6)
    expect(
      await within(screen.getByTestId('photo-FRONT')).findByRole('img', { name: 'সামনে' }),
    ).toBeInTheDocument()
    expect(within(screen.getByTestId('photo-LEFT')).getByText('এখনও ছবি নেই')).toBeInTheDocument() // history only
    expect(
      within(screen.getByTestId('photo-CHASSIS_NO')).getByText('এখনও ছবি নেই'),
    ).toBeInTheDocument()
    for (const slot of slots)
      expect(within(slot).getByText(/ফাইল এখানে টেনে আনুন/)).toBeInTheDocument()
  })

  it('has no upload control without vehicle.manage', () => {
    as(['page.vehicles'])
    renderWithProviders(<PhotoGrid vehicleId="v1" photos={[]} />)
    expect(screen.getAllByRole('listitem')).toHaveLength(6)
    expect(screen.queryByText(/ফাইল এখানে টেনে আনুন/)).toBeNull()
  })
})

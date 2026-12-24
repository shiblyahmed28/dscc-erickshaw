import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { actAsHeaders, getActAs, setActAs } from '@/shared/api/actAs'
import { renderWithProviders } from '@/test/utils'
import { ActAsGate } from './ActAs'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false, isPending: false },
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

beforeEach(() => {
  sessionStorage.clear()
  mocks.apiFetch.mockReset()
  mocks.me = { data: { is_super_admin: true }, isError: false, isPending: false }
})

describe('act as', () => {
  it('sends the header only on the matching portal API and only when chosen', () => {
    expect(actAsHeaders('/citizen/me/')).toEqual({})
    setActAs('citizen', { id: 'c-1', label: 'Rahim' })
    setActAs('manufacturer', { id: 'm-1', label: 'Acme' })
    expect(actAsHeaders('/citizen/applications/')).toEqual({ 'X-Act-As-Citizen': 'c-1' })
    expect(actAsHeaders('/fleet/portal/models/')).toEqual({ 'X-Act-As-Manufacturer': 'm-1' })
    expect(actAsHeaders('/workflow/applications/')).toEqual({})
    setActAs('citizen', null)
    expect(getActAs('citizen')).toBeNull()
  })

  it('shows the picker to the super admin until someone is chosen, then the page with a banner', async () => {
    mocks.apiFetch.mockResolvedValue([
      { id: 'c-1', name_bn: 'রহিম', name_en: 'Rahim', contact: 'rahim@example.com' },
    ])
    renderWithProviders(
      <ActAsGate kind="citizen">
        <p>citizen home</p>
      </ActAsGate>,
    )
    expect(screen.queryByText('citizen home')).toBeNull()
    await userEvent.click(await screen.findByRole('button', { name: /rahim|রহিম/i }))
    expect(await screen.findByText('citizen home')).toBeInTheDocument()
    expect(getActAs('citizen')?.id).toBe('c-1')
    expect(getActAs('citizen')?.name).toMatch(/Rahim|রহিম/)
    await userEvent.click(screen.getByRole('button', { name: /Stop acting|কাজ বন্ধ/ }))
    await waitFor(() => expect(screen.queryByText('citizen home')).toBeNull())
    expect(getActAs('citizen')).toBeNull()
  })

  it('leaves the page alone for everybody else', () => {
    mocks.me = { data: { is_super_admin: false }, isError: false, isPending: false }
    renderWithProviders(
      <ActAsGate kind="manufacturer">
        <p>portal</p>
      </ActAsGate>,
    )
    expect(screen.getByText('portal')).toBeInTheDocument()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })
})

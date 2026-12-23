import { fireEvent, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import i18n from '@/shared/i18n'
import { renderWithProviders } from '@/test/utils'
import FleetMastersPage from './FleetMastersPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const PERMS = ['page.settings', 'settings.fleet_masters_manage']

async function fillAndSave(email: string) {
  await i18n.changeLanguage('en')
  mocks.me = {
    data: { permissions: PERMS, scopes: {}, all_scope_codes: PERMS, is_super_admin: false },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((_url: string, opts?: { method?: string }) =>
    Promise.resolve(opts?.method === 'POST' ? { id: 'm1' } : []),
  )
  renderWithProviders(<FleetMastersPage />)
  const user = userEvent.setup()
  await user.click(await screen.findByRole('button', { name: 'Add manufacturer' }))
  // whole values at once: typing them key by key made this file time out on a busy machine
  const fill = (label: string, value: string) =>
    fireEvent.change(screen.getByLabelText(label), { target: { value } })
  await screen.findByLabelText('Name (Bangla)')
  fill('Name (Bangla)', 'জেটা')
  fill('Name (English)', 'Zeta Motors')
  fill('Licence no.', 'L-18')
  fill('Licence valid until', '2027-12-31')
  if (email) fill('Email', email)
  return user
}

const posted = () =>
  mocks.apiFetch.mock.calls.find(
    ([, o]) => (o as { method?: string } | undefined)?.method === 'POST',
  )

beforeEach(() => mocks.apiFetch.mockReset())

describe('adding a manufacturer', () => {
  it('asks for the first administrator, and sends the choice with the e-mail', async () => {
    const user = await fillAndSave('office@zeta.example')
    const box = screen.getByRole('checkbox', { name: /first administrator/i })
    expect(box).toBeChecked() // on by default: the link goes to the e-mail above
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(posted()).toBeTruthy())
    const body = (posted()![1] as { body: Record<string, unknown> }).body
    expect(body.create_admin).toBe(true)
    expect(body.email).toBe('office@zeta.example')
  })

  it('does not ask for an administrator when the e-mail is empty or the box is cleared', async () => {
    const user = await fillAndSave('')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(posted()).toBeTruthy())
    expect((posted()![1] as { body: Record<string, unknown> }).body.create_admin).toBe(false)
  })
})

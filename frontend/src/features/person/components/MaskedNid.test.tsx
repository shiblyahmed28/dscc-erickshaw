import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { MaskedNid } from './MaskedNid'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})
afterEach(() => {
  vi.useRealTimers()
})

describe('MaskedNid', () => {
  it('shows only the masked NID and no button without person.view_full_nid', () => {
    as(['page.owners'])
    renderWithProviders(<MaskedNid personId="p1" masked="•••••• 4567" />)
    expect(screen.getByTestId('nid-value')).toHaveTextContent('•••••• ৪৫৬৭')
    expect(screen.queryByRole('button', { name: /দেখুন/ })).toBeNull()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('asks for a reason of at least 10 characters before any request', async () => {
    as(['person.view_full_nid'])
    renderWithProviders(<MaskedNid personId="p1" masked="•••••• 4567" />)
    await userEvent.click(screen.getByRole('button', { name: /দেখুন/ }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.type(within(dialog).getByLabelText(/কারণ/), 'short')
    await userEvent.click(within(dialog).getByRole('button', { name: 'এনআইডি দেখান' }))
    expect(within(dialog).getByRole('alert')).toHaveTextContent('কমপক্ষে ১০ অক্ষরের কারণ লিখুন')
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('reveals for 30 seconds with the reason sent in the body, then masks again', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    as(['person.view_full_nid'])
    mocks.apiFetch.mockResolvedValue({ nid: '9991234567', expires_in: 30 })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderWithProviders(<MaskedNid personId="p1" masked="•••••• 4567" />)
    await user.click(screen.getByRole('button', { name: /দেখুন/ }))
    const dialog = await screen.findByRole('dialog')
    await user.type(within(dialog).getByLabelText(/কারণ/), 'Checking against the NID copy')
    await user.click(within(dialog).getByRole('button', { name: 'এনআইডি দেখান' }))
    await waitFor(() => expect(screen.getByTestId('nid-value')).toHaveTextContent('৯৯৯১২৩৪৫৬৭'))
    expect(mocks.apiFetch).toHaveBeenCalledWith('/person/persons/p1/reveal-nid/', {
      method: 'POST',
      body: { reason: 'Checking against the NID copy' },
    })
    expect(screen.getByRole('status')).toHaveTextContent('সেকেন্ড')
    act(() => {
      vi.advanceTimersByTime(31_000)
    })
    await waitFor(() => expect(screen.getByTestId('nid-value')).toHaveTextContent('•••••• ৪৫৬৭'))
    expect(screen.queryByText('৯৯৯১২৩৪৫৬৭')).toBeNull()
  })

  it('can be hidden at once', async () => {
    as(['person.view_full_nid'])
    mocks.apiFetch.mockResolvedValue({ nid: '9991234567', expires_in: 30 })
    renderWithProviders(<MaskedNid personId="p1" masked="•••••• 4567" />)
    await userEvent.click(screen.getByRole('button', { name: /দেখুন/ }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.type(within(dialog).getByLabelText(/কারণ/), 'Checking against the NID copy')
    await userEvent.click(within(dialog).getByRole('button', { name: 'এনআইডি দেখান' }))
    await userEvent.click(await screen.findByRole('button', { name: /লুকান/ }))
    expect(screen.getByTestId('nid-value')).toHaveTextContent('•••••• ৪৫৬৭')
  })
})

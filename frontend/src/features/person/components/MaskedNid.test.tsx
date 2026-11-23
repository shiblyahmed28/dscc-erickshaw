import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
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

describe('MaskedNid', () => {
  it('shows only the masked NID and asks for nothing without person.view_full_nid', () => {
    as(['page.owners'])
    renderWithProviders(<MaskedNid personId="p1" masked="•••••• 4567" />)
    expect(screen.getByTestId('nid-value')).toHaveTextContent('•••••• ৪৫৬৭')
    expect(screen.queryByRole('button')).toBeNull()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('shows the full NID at once for a holder, with no reason prompt', async () => {
    as(['person.view_full_nid'])
    mocks.apiFetch.mockResolvedValue({ nid: '9991234567', expires_in: 30 })
    renderWithProviders(<MaskedNid personId="p1" masked="•••••• 4567" />)
    await waitFor(() => expect(screen.getByTestId('nid-value')).toHaveTextContent('৯৯৯১২৩৪৫৬৭'))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/person/persons/p1/reveal-nid/', {
      method: 'POST',
      body: { reason: '' },
    })
  })

  it('can be hidden and shown again', async () => {
    as(['person.view_full_nid'])
    mocks.apiFetch.mockResolvedValue({ nid: '9991234567', expires_in: 30 })
    renderWithProviders(<MaskedNid personId="p1" masked="•••••• 4567" />)
    await userEvent.click(await screen.findByRole('button', { name: /লুকান/ }))
    expect(screen.getByTestId('nid-value')).toHaveTextContent('•••••• ৪৫৬৭')
    await userEvent.click(screen.getByRole('button', { name: /দেখুন/ }))
    expect(screen.getByTestId('nid-value')).toHaveTextContent('৯৯৯১২৩৪৫৬৭')
  })

  it('says so when no NID is recorded', () => {
    as(['person.view_full_nid'])
    renderWithProviders(<MaskedNid personId="p1" masked="" />)
    expect(screen.getByText('এনআইডি নথিভুক্ত নেই')).toBeInTheDocument()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })
})

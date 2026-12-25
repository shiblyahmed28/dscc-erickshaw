import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/person.json'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { NidCheckPanel } from './NidCheckPanel'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: [], is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['person.nid_verify'])
})

const done = (result: string, mismatched: unknown[] = []) => ({
  result,
  matched: [],
  mismatched,
  checked_at: '2026-11-24T10:00:00+06:00',
})

describe('NidCheckPanel', () => {
  it('has no button without person.nid_verify but still shows the last result', () => {
    as([])
    renderWithProviders(
      <NidCheckPanel
        path="/x/"
        last={{ result: 'VERIFIED', mismatched: [], checked_at: '2026-11-24T10:00:00+06:00' }}
      />,
    )
    expect(screen.queryByRole('button', { name: bn.nidCheck.button })).toBeNull()
    expect(screen.getByText(bn.nidCheck.result.VERIFIED)).toBeInTheDocument()
  })

  it.each([
    ['VERIFIED', bn.nidCheck.result.VERIFIED],
    ['NOT_FOUND', bn.nidCheck.result.NOT_FOUND],
    ['BLOCKED', bn.nidCheck.result.BLOCKED],
  ])('shows the %s outcome after the check', async (result, label) => {
    mocks.apiFetch.mockResolvedValue(done(result))
    renderWithProviders(<NidCheckPanel path="/x/" body={{ nid: '1' }} />)
    await userEvent.click(screen.getByRole('button', { name: bn.nidCheck.button }))
    expect(await screen.findByText(label)).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/x/', { method: 'POST', body: { nid: '1' } })
    expect(screen.queryByTestId('nid-differences')).toBeNull()
  })

  it('shows what differs, entered against on the record, right after a partial match', async () => {
    mocks.apiFetch.mockResolvedValue(
      done('PARTIAL', [
        { field: 'name_en', submitted: 'Rahim', on_record: 'Karim' },
        { field: 'date_of_birth', submitted: '1991-08-14', on_record: '1991-08-13' },
      ]),
    )
    renderWithProviders(<NidCheckPanel path="/x/" />)
    await userEvent.click(screen.getByRole('button', { name: bn.nidCheck.button }))
    const table = await screen.findByTestId('nid-differences')
    expect(within(table).getByText('১৩ আগস্ট ১৯৯১')).toBeInTheDocument()
    expect(within(table).getByText(bn.nidCheck.fields.name_en)).toBeInTheDocument()
    expect(within(table).getByText('Rahim')).toBeInTheDocument()
    expect(within(table).getByText('Karim')).toBeInTheDocument()
    expect(screen.getByText(bn.nidCheck.result.PARTIAL)).toBeInTheDocument()
  })

  it('lists only the field names for a stored partial result (values are never kept)', () => {
    renderWithProviders(
      <NidCheckPanel
        path="/x/"
        last={{
          result: 'PARTIAL',
          mismatched: [{ field: 'date_of_birth' }],
          checked_at: '2026-11-24T10:00:00+06:00',
        }}
      />,
    )
    const table = screen.getByTestId('nid-differences')
    expect(within(table).getByText(bn.nidCheck.fields.date_of_birth)).toBeInTheDocument()
    expect(within(table).queryByText(bn.nidCheck.submitted)).toBeNull()
  })

  it('says to try again when the NID service is unavailable', async () => {
    mocks.apiFetch.mockRejectedValue(
      new ApiError({
        status: 422,
        type: 'http',
        code: 'NID_SERVICE_UNAVAILABLE',
        messageBn: 'এনআইডি সেবা এখন পাওয়া যাচ্ছে না; আবার চেষ্টা করুন।',
        messageEn: 'The NID service is not available right now. Try again.',
      }),
    )
    renderWithProviders(<NidCheckPanel path="/x/" />)
    await userEvent.click(screen.getByRole('button', { name: bn.nidCheck.button }))
    expect(await screen.findByRole('alert')).toHaveTextContent('আবার চেষ্টা করুন')
    await waitFor(() => expect(screen.queryByText(bn.nidCheck.result.VERIFIED)).toBeNull())
  })

  it('can be switched off', () => {
    renderWithProviders(<NidCheckPanel path="/x/" disabled />)
    expect(screen.getByRole('button', { name: bn.nidCheck.button })).toBeDisabled()
  })
})

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import settings from '@/locales/bn/settings.json'
import { renderWithProviders } from '@/test/utils'
import OffencesPage from './pages/OffencesPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: {
    data: {
      id: 'padmin',
      permissions: ['settings.police.enforcement'],
      scopes: {},
      all_scope_codes: ['settings.police.enforcement'],
      is_super_admin: false,
    },
    isError: false,
  },
}))

vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const VERSION = {
  id: 'v1',
  code: 'R19-OVERSPEED',
  fine_amount: '1000.00',
  repeat_amount: '2000.00',
  vat_applicable: false,
  effective_from: '2026-10-29',
  effective_to: null,
}
const ROW = {
  id: 'o1',
  offence_code: 'R19-OVERSPEED',
  title_bn: 'অতিরিক্ত গতিতে গাড়ি চালানো',
  title_en: 'Over speeding',
  description_bn: '',
  description_en: '',
  rule_ref: 'Rule 19, S.R.O. 384-Law/2026',
  fine_amount: '1000.00',
  repeat_amount: '2000.00',
  current: VERSION,
  upcoming: null,
  is_active: true,
}
const PLAN = {
  kind: 'change',
  effective_from: '2026-12-10',
  effective_to: null,
  adjusts: [],
  deletes: null,
  back_dated: false,
  open_deadlines: [],
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path === '/enforcement/offence-types/?all=1') return Promise.resolve([ROW])
    return Promise.resolve({ plan: PLAN, version: null })
  })
})

describe('offences and fines (Police settings)', () => {
  it('lists every offence with today’s fine and repeat fine', async () => {
    renderWithProviders(<OffencesPage />)
    const row = (await screen.findByText(ROW.title_bn)).closest('tr')
    expect(row).not.toBeNull()
    expect(within(row as HTMLElement).getByText(/১,০০০/)).toBeInTheDocument()
    expect(within(row as HTMLElement).getByText(/২,০০০/)).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/offence-types/?all=1')
  })

  it('lets a repeat fine equal to the fine follow a new fine', async () => {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/enforcement/offence-types/?all=1')
        return Promise.resolve([{ ...ROW, repeat_amount: '1000.00' }])
      return Promise.resolve({ plan: PLAN, version: null })
    })
    const user = userEvent.setup()
    renderWithProviders(<OffencesPage />)
    await user.click(await screen.findByRole('button', { name: settings.offences.changeFine }))
    expect(screen.getByLabelText(settings.offences.repeatLabel)).toHaveValue('')
    const fine = screen.getByLabelText(settings.offences.fineLabel)
    await user.clear(fine)
    await user.type(fine, '1500')
    await user.type(screen.getByLabelText(settings.change.reason), 'r')
    await user.click(screen.getByRole('button', { name: settings.change.review }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/offence-types/o1/change-fine/', {
        method: 'POST',
        body: expect.objectContaining({ fine_amount: '1500', repeat_amount: '' }),
      }),
    )
  })

  it('changes a fine from a date: a dry run first, then the change', async () => {
    const user = userEvent.setup()
    renderWithProviders(<OffencesPage />)
    await user.click(await screen.findByRole('button', { name: settings.offences.changeFine }))
    const fine = screen.getByLabelText(settings.offences.fineLabel)
    await user.clear(fine)
    await user.type(fine, '1200')
    await user.type(screen.getByLabelText(settings.change.reason), 'Police order 12/2026')
    await user.click(screen.getByRole('button', { name: settings.change.review }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/offence-types/o1/change-fine/', {
        method: 'POST',
        body: expect.objectContaining({ fine_amount: '1200', dry_run: true }),
      }),
    )
    await user.click(await screen.findByRole('button', { name: settings.change.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/enforcement/offence-types/o1/change-fine/', {
        method: 'POST',
        body: expect.objectContaining({
          fine_amount: '1200',
          repeat_amount: '2000.00',
          reason: 'Police order 12/2026',
          dry_run: false,
        }),
      }),
    )
  })
})

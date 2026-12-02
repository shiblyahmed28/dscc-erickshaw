import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import type { Organisation, Role } from '../types'
import { UserForm } from './UserForm'

vi.mock('@/shared/api/client', () => ({ apiFetch: vi.fn(() => Promise.resolve([])) }))

const role = (code: string, kind: Role['organisation_kind'], name: string) =>
  ({
    id: `r-${code}`,
    code,
    name_bn: name,
    name_en: name,
    is_active: true,
    rank: 1,
    organisation_kind: kind,
  }) as unknown as Role
const org = (code: string, kind: Organisation['kind'], name: string) =>
  ({
    id: `o-${code}`,
    code,
    kind,
    name_bn: name,
    name_en: name,
    is_active: true,
  }) as unknown as Organisation

const ROLES = [role('cro', 'DSCC', 'সিআরও'), role('police_inspector', 'POLICE', 'পুলিশ পরিদর্শক')]

describe('UserForm organisations (W1.1)', () => {
  it('offers only the roles that fit the chosen organisation', async () => {
    renderWithProviders(
      <UserForm
        mode="create"
        roles={ROLES}
        offices={[]}
        organisations={[org('DSCC', 'DSCC', 'ডিএসসিসি'), org('POLICE', 'POLICE', 'পুলিশ')]}
      />,
    )
    await userEvent.selectOptions(screen.getByLabelText('প্রতিষ্ঠান'), 'o-POLICE')
    await userEvent.click(screen.getByRole('button', { name: 'রোল যোগ করুন' }))
    const select = screen.getByLabelText('রোল')
    expect(within(select).getByRole('option', { name: 'পুলিশ পরিদর্শক' })).toBeInTheDocument()
    expect(within(select).queryByRole('option', { name: 'সিআরও' })).not.toBeInTheDocument()
  })

  // X3.4: a DSCC administrator also manages the Committee organisation; the form must say which
  it('preselects the City Corporation when there is a choice', async () => {
    renderWithProviders(
      <UserForm
        mode="create"
        roles={ROLES}
        offices={[]}
        organisations={[org('COMMITTEE', 'COMMITTEE', 'কমিটি'), org('DSCC', 'DSCC', 'ডিএসসিসি')]}
      />,
    )
    expect(screen.getByLabelText('প্রতিষ্ঠান')).toHaveValue('o-DSCC')
    await userEvent.click(screen.getByRole('button', { name: 'রোল যোগ করুন' }))
    expect(
      within(screen.getByLabelText('রোল')).getByRole('option', { name: 'সিআরও' }),
    ).toBeInTheDocument()
  })

  it('hides the organisation choice for an organisation admin with a single organisation', async () => {
    renderWithProviders(
      <UserForm
        mode="create"
        roles={ROLES}
        offices={[]}
        organisations={[org('POLICE', 'POLICE', 'পুলিশ')]}
      />,
    )
    expect(screen.queryByLabelText('প্রতিষ্ঠান')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'রোল যোগ করুন' }))
    const select = screen.getByLabelText('রোল')
    expect(within(select).queryByRole('option', { name: 'সিআরও' })).not.toBeInTheDocument()
    expect(within(select).getByRole('option', { name: 'পুলিশ পরিদর্শক' })).toBeInTheDocument()
  })
})

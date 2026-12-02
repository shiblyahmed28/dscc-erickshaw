import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import RoleEditorPage from './RoleEditorPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const perm = (code: string, module: string, kind: string, en: string) => ({
  id: code,
  code,
  module,
  kind,
  name_bn: `${en}-bn`,
  name_en: en,
  description_bn: '',
  description_en: '',
  is_active: true,
})
const CATALOGUE = [
  perm('page.users', 'admin', 'PAGE', 'Users'),
  perm('page.audit', 'admin', 'PAGE', 'Audit'),
  perm('user.manage', 'admin', 'ACTION', 'Manage'),
]
const ROLE = (over = {}) => ({
  id: 'r1',
  code: 'zone_clerk',
  name_bn: 'জোন কেরানি',
  name_en: 'Zone clerk',
  description_bn: '',
  description_en: '',
  rank: 10,
  is_system: false,
  is_active: true,
  user_count: 0,
  permission_count: 2,
  ...over,
})

function setup(role = ROLE(), manage = true) {
  mocks.me = {
    data: {
      permissions: manage ? ['page.roles', 'role.manage'] : ['page.roles'],
      scopes: {},
      all_scope_codes: [],
    },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (url === '/iam/roles/') return Promise.resolve([role])
    if (url === '/iam/permissions/') return Promise.resolve(CATALOGUE)
    if (url === '/iam/roles/r1/permissions/' && init?.method === 'PUT')
      return Promise.resolve({ codes: [], added: [], removed: [] })
    if (url === '/iam/roles/r1/permissions/')
      return Promise.resolve({ codes: ['page.users', 'user.manage'] })
    return Promise.resolve({})
  })
  return renderWithProviders(
    <Routes>
      <Route path="/roles/:id" element={<RoleEditorPage />} />
    </Routes>,
    { route: '/roles/r1' },
  )
}

const puts = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'PUT')

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('RoleEditorPage', () => {
  it('shows the role with its current permissions ticked', async () => {
    setup()
    expect(await screen.findByRole('heading', { name: 'জোন কেরানি' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('checkbox', { name: 'Manage-bn' })).toBeChecked())
    expect(screen.getByRole('checkbox', { name: 'Audit-bn' })).not.toBeChecked()
    expect(screen.getByRole('button', { name: 'সংরক্ষণ' })).toBeDisabled() // nothing changed yet
  })

  it('shows a diff summary before saving permission changes, then saves the full list', async () => {
    setup()
    await userEvent.click(await screen.findByRole('checkbox', { name: 'Audit-bn' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Manage-bn' }))
    expect(screen.getByText('আপনার অসংরক্ষিত পরিবর্তন আছে')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))

    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText('+১ / −১')).toBeInTheDocument()
    expect(within(dialog).getByText('Audit-bn')).toBeInTheDocument() // added
    expect(within(dialog).getByText('Manage-bn')).toBeInTheDocument() // removed
    expect(puts()).toHaveLength(0) // nothing is sent before confirming

    await userEvent.click(within(dialog).getByRole('button', { name: 'সংরক্ষণ' }))
    await waitFor(() => expect(puts()).toHaveLength(1))
    expect(puts()[0]?.[1].body).toEqual({ codes: ['page.audit', 'page.users'] })
  })

  it('cancelling the confirmation sends nothing', async () => {
    setup()
    await userEvent.click(await screen.findByRole('checkbox', { name: 'Audit-bn' }))
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    await userEvent.click(
      within(await screen.findByRole('dialog')).getByRole('button', { name: 'বাতিল' }),
    )
    expect(puts()).toHaveLength(0)
  })

  it('is read-only without role.manage', async () => {
    setup(ROLE(), false)
    await screen.findByRole('heading', { name: 'জোন কেরানি' })
    for (const box of screen.getAllByRole('checkbox')) expect(box).toBeDisabled()
    expect(screen.queryByRole('button', { name: 'সংরক্ষণ' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'রোল মুছুন' })).toBeNull()
  })

  it('system roles cannot be deleted and the super administrator is locked', async () => {
    setup(ROLE({ is_system: true, code: 'super_admin' }))
    await screen.findByText('সুপার অ্যাডমিনের সব অনুমতি সবসময় থাকে।')
    expect(screen.queryByRole('button', { name: 'রোল মুছুন' })).toBeNull()
    for (const box of screen.getAllByRole('checkbox')) expect(box).toBeChecked()
  })
})

// X3.4: a DSCC administrator sees the committee roles to grant them, but does not edit them
describe('RoleEditorPage: a role of another organisation kind', () => {
  it('is read only for who is not the super administrator', async () => {
    setup(ROLE({ organisation_kind: 'COMMITTEE' }))
    mocks.me = {
      data: {
        permissions: ['page.roles', 'role.manage'],
        scopes: {},
        all_scope_codes: [],
        organisation: { kind: 'DSCC' },
        is_super_admin: false,
      },
      isError: false,
    }
    await waitFor(() => expect(screen.getByRole('checkbox', { name: 'Manage-bn' })).toBeDisabled())
    expect(screen.queryByRole('button', { name: 'সংরক্ষণ' })).toBeNull()
  })
})

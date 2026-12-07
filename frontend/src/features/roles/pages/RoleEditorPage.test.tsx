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
    if (url === '/geo/op-zones/')
      return Promise.resolve([
        { id: 'z1', name_bn: 'জোন-১', name_en: 'Zone 1', colour_hex: '#0a0', area_code_bn: 'ক' },
      ])
    if (url.startsWith('/geo/') || url === '/iam/offices/') return Promise.resolve([])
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

// X10.1: default zones, search, deactivation, and the admin roles only the super admin edits
describe('RoleEditorPage: X10.1', () => {
  const patches = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'PATCH')

  it('saves the default zones with the role', async () => {
    setup(ROLE({ default_scope_type: 'ALL', default_scope_ids: [] }))
    const kind = await screen.findByLabelText('পূর্বনির্ধারিত জোন')
    expect(kind).toHaveValue('ALL')
    await userEvent.selectOptions(kind, 'OP_ZONE')
    // no zone ticked yet: refused before anything is sent (the server would answer SCOPE_INVALID)
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('অন্তত একটি জোন')
    expect(patches()).toHaveLength(0)
    await userEvent.click(await screen.findByRole('checkbox', { name: /জোন-১/ }))
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    await waitFor(() => expect(patches()).toHaveLength(1))
    expect(patches()[0]?.[1].body).toMatchObject({
      default_scope_type: 'OP_ZONE',
      default_scope_ids: ['z1'],
    })
  })

  it('narrows the permission list with the search box', async () => {
    setup()
    await screen.findByRole('checkbox', { name: 'Audit-bn' })
    await userEvent.type(screen.getByLabelText('অনুমতি খুঁজুন'), 'audit')
    expect(screen.getByRole('checkbox', { name: 'Audit-bn' })).toBeInTheDocument()
    expect(screen.queryByRole('checkbox', { name: 'Manage-bn' })).toBeNull()
  })

  it('deactivates a custom role instead of deleting it', async () => {
    setup()
    await userEvent.click(await screen.findByRole('button', { name: 'রোল নিষ্ক্রিয় করুন' }))
    await waitFor(() => expect(patches()).toHaveLength(1))
    expect(patches()[0]?.[1].body).toEqual({ is_active: false })
  })

  it('locks the DSCC admin role for an administrator who is not the super admin', async () => {
    setup(ROLE({ code: 'dscc_admin', is_system: true, organisation_kind: 'DSCC' }))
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

import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { Can } from './Can'
import { RequirePermission } from './RequirePermission'

const mocks = vi.hoisted(() => ({ me: { data: undefined as unknown, isError: false } }))
vi.mock('./useMe', () => ({ useMe: () => mocks.me }))

beforeEach(() => {
  mocks.me = {
    data: {
      permissions: ['page.users', 'page.vehicles'],
      scopes: { 'page.vehicles': [{ type: 'OP_ZONE', ids: ['z1'] }] },
      all_scope_codes: ['page.users'],
    },
    isError: false,
  }
})

describe('Can', () => {
  it('renders children only for a held permission', () => {
    renderWithProviders(
      <>
        <Can perm="page.users">yes</Can>
        <Can perm="user.manage">no</Can>
      </>,
    )
    expect(screen.getByText('yes')).toBeInTheDocument()
    expect(screen.queryByText('no')).toBeNull()
  })

  it('accepts several codes (any one is enough) and a fallback', () => {
    renderWithProviders(
      <>
        <Can perm={['user.manage', 'page.vehicles']}>any</Can>
        <Can perm="role.manage" fallback={<span>denied</span>}>
          hidden
        </Can>
      </>,
    )
    expect(screen.getByText('any')).toBeInTheDocument()
    expect(screen.getByText('denied')).toBeInTheDocument()
  })

  it('shows nothing while the permissions are unknown', () => {
    mocks.me = { data: undefined, isError: false }
    renderWithProviders(<Can perm="page.users">yes</Can>)
    expect(screen.queryByText('yes')).toBeNull()
  })
})

describe('RequirePermission', () => {
  it('lets a permitted user through', () => {
    renderWithProviders(
      <RequirePermission perm="page.users">
        <p>users page</p>
      </RequirePermission>,
    )
    expect(screen.getByText('users page')).toBeInTheDocument()
  })

  it('shows the 403 page when the permission is missing', () => {
    renderWithProviders(
      <RequirePermission perm="role.manage">
        <p>roles page</p>
      </RequirePermission>,
    )
    expect(screen.getByText('অনুমতি নেই')).toBeInTheDocument()
    expect(screen.queryByText('roles page')).toBeNull()
  })

  it('shows an error (not 403) when the permissions could not be loaded', () => {
    mocks.me = { data: undefined, isError: true }
    renderWithProviders(
      <RequirePermission perm="page.users">
        <p>users page</p>
      </RequirePermission>,
    )
    expect(screen.getByRole('alert')).toBeInTheDocument()
    expect(screen.queryByText('অনুমতি নেই')).toBeNull()
  })
})

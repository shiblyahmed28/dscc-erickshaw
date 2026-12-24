import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { listAll } from '@/shared/api/listAll'
import type {
  Assignment,
  LoginEvent,
  Office,
  Organisation,
  Paginated,
  Permission,
  Role,
  ScopeType,
  UserRow,
} from '../types'

export const PAGE_SIZE = 25

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && String(v).trim() !== '') p.set(k, String(v).trim())
  }
  return p.toString()
}

// ------------------------------------------------------------------ users

export interface UserFilters {
  search: string
  is_active: '' | 'true' | 'false'
}
export const EMPTY_USER_FILTERS: UserFilters = { search: '', is_active: '' }

export function useUsers(filters: UserFilters, page: number) {
  return useQuery({
    queryKey: ['iam', 'users', filters, page],
    queryFn: () =>
      apiFetch<Paginated<UserRow>>(`/iam/users/?${qs({ ...filters, page, page_size: PAGE_SIZE })}`),
    placeholderData: keepPreviousData,
  })
}

/** Every active staff account, for a pick list: a page at a time would hide the later ones. */
export function useActiveStaff() {
  return useQuery({
    queryKey: ['iam', 'users', 'activeStaff'],
    queryFn: () => listAll<UserRow>('/iam/users/', new URLSearchParams({ is_active: 'true' })),
  })
}

export function useUser(id: string | undefined) {
  return useQuery({
    queryKey: ['iam', 'user', id],
    queryFn: () => apiFetch<UserRow>(`/iam/users/${id}/`),
    enabled: !!id,
  })
}

export interface UserProfileBody {
  full_name_bn?: string
  full_name_en?: string
  phone?: string
  job_role?: string
  designation_bn?: string
  designation_en?: string
  rank_bn?: string
  rank_en?: string
  posting_office_id?: string | null
}

export interface UserCreateBody extends UserProfileBody {
  email: string
  organisation_id?: string | null
  full_name_bn: string
  roles: Array<{
    role_id: string
    scope_type: string
    scope_ids: string[]
    valid_from: string | null
    valid_to: string | null
  }>
  password_mode: 'temporary' | 'email_link'
  temporary_password?: string
}

export type UserCreated = UserRow & { temporary_password: string | null }

function useInvalidateUsers() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['iam'] })
}

export function useCreateUser() {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: (body: UserCreateBody) =>
      apiFetch<UserCreated>('/iam/users/', { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

export function useUpdateUser(id: string) {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: (body: UserProfileBody) =>
      apiFetch<UserRow>(`/iam/users/${id}/`, { method: 'PATCH', body }),
    onSuccess: invalidate,
  })
}

export function useSetActive(id: string) {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: ({ active, reason }: { active: boolean; reason: string }) =>
      apiFetch<UserRow>(`/iam/users/${id}/${active ? 'enable' : 'disable'}/`, {
        method: 'POST',
        body: { reason },
      }),
    onSuccess: invalidate,
  })
}

export function useResetPassword(id: string) {
  return useMutation({
    mutationFn: (mode: 'temporary' | 'email_link') =>
      apiFetch<{ temporary_password: string | null }>(`/iam/users/${id}/reset-password/`, {
        method: 'POST',
        body: { mode },
      }),
  })
}

export function useResendSetup(id: string) {
  return useMutation({
    mutationFn: () => apiFetch<void>(`/iam/users/${id}/resend-setup/`, { method: 'POST' }),
  })
}

export interface AssignmentBody {
  role_id: string
  scope_type: string
  scope_ids: string[]
  valid_from: string | null
  valid_to: string | null
}

export function useAddAssignment(userId: string) {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: (body: AssignmentBody) =>
      apiFetch<Assignment>(`/iam/users/${userId}/roles/`, { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

export function useEndAssignment(userId: string) {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: (assignmentId: string) =>
      apiFetch<Assignment>(`/iam/users/${userId}/roles/${assignmentId}/`, { method: 'DELETE' }),
    onSuccess: invalidate,
  })
}

// ------------------------------------------------------------------ roles & permissions

export function useRoles() {
  return useQuery({ queryKey: ['iam', 'roles'], queryFn: () => apiFetch<Role[]>('/iam/roles/') })
}

export function usePermissions() {
  return useQuery({
    queryKey: ['iam', 'permissions'],
    queryFn: () => apiFetch<Permission[]>('/iam/permissions/'),
    staleTime: 10 * 60_000,
  })
}

export function useRolePermissions(roleId: string | undefined) {
  return useQuery({
    queryKey: ['iam', 'role-permissions', roleId],
    queryFn: () => apiFetch<{ codes: string[] }>(`/iam/roles/${roleId}/permissions/`),
    enabled: !!roleId,
  })
}

export interface RoleFields {
  name_bn: string
  name_en: string
  description_bn: string
  description_en: string
  rank: number
  /** X10.1: the zones the role usually works in (pre-fill a new assignment). */
  default_scope_type: ScopeType
  default_scope_ids: string[]
}

export function useCreateRole() {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: (
      body: RoleFields & {
        code: string
        copy_from: string | null
        permissions: string[]
        organisation_kind?: string
      },
    ) => apiFetch<Role>('/iam/roles/', { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

export function useSaveRole(id: string) {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: async (input: { fields: RoleFields | null; codes: string[] | null }) => {
      if (input.fields)
        await apiFetch<Role>(`/iam/roles/${id}/`, { method: 'PATCH', body: input.fields })
      if (input.codes)
        await apiFetch(`/iam/roles/${id}/permissions/`, {
          method: 'PUT',
          body: { codes: input.codes },
        })
    },
    onSuccess: invalidate,
  })
}

/** Deactivate or activate a role (X10.1: a role users hold is deactivated, never deleted). */
export function useSetRoleActive(id: string) {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: (isActive: boolean) =>
      apiFetch<Role>(`/iam/roles/${id}/`, { method: 'PATCH', body: { is_active: isActive } }),
    onSuccess: invalidate,
  })
}

export function useDeleteRole(id: string) {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: () => apiFetch<void>(`/iam/roles/${id}/`, { method: 'DELETE' }),
    onSuccess: invalidate,
  })
}

// ------------------------------------------------------------------ offices

export function useOrganisations() {
  return useQuery({
    queryKey: ['iam', 'organisations'],
    queryFn: () => apiFetch<Organisation[]>('/iam/organisations/'),
  })
}

export function useOffices(enabled = true) {
  return useQuery({
    queryKey: ['iam', 'offices'],
    queryFn: () => apiFetch<Office[]>('/iam/offices/'),
    enabled,
  })
}

export type OfficeBody = Omit<Office, 'id' | 'is_sample'>

export function useSaveOffice(id: string | null) {
  const invalidate = useInvalidateUsers()
  return useMutation({
    mutationFn: (body: Partial<OfficeBody>) =>
      id
        ? apiFetch<Office>(`/iam/offices/${id}/`, { method: 'PATCH', body })
        : apiFetch<Office>('/iam/offices/', { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

// ------------------------------------------------------------------ login events

export interface LoginFilters {
  email: string
  result: string
  date_from: string
  date_to: string
}
export const EMPTY_LOGIN_FILTERS: LoginFilters = {
  email: '',
  result: '',
  date_from: '',
  date_to: '',
}

export function useLoginEvents(filters: LoginFilters, page: number, userId?: string) {
  return useQuery({
    queryKey: ['iam', 'login-events', filters, page, userId],
    queryFn: () =>
      apiFetch<Paginated<LoginEvent>>(
        `/iam/login-events/?${qs({ ...filters, user: userId, page, page_size: PAGE_SIZE })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

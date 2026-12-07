import type { components } from '@/shared/api/schema'

type S = components['schemas']

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export type ScopeType = 'ALL' | 'OP_ZONE' | 'WARD' | 'OFFICE' | 'POLICE_DIVISION' | 'MANUFACTURER'
export type OrganisationKind =
  'DSCC' | 'POLICE' | 'TREASURY' | 'MANUFACTURER' | 'COMMITTEE' | 'CITIZEN'
export type RoleKind = 'DSCC' | 'POLICE' | 'MANUFACTURER' | 'COMMITTEE' | 'SYSTEM'
export type PermissionKind = 'PAGE' | 'ACTION' | 'FIELD' | 'REPORT'
export const PERMISSION_KINDS: PermissionKind[] = ['PAGE', 'ACTION', 'FIELD', 'REPORT']

export type OfficeBrief = S['OfficeBrief']
export type Organisation = Omit<S['Organisation'], 'kind'> & { readonly kind: OrganisationKind }
export type OrganisationBrief = Omit<S['OrganisationBrief'], 'kind'> & {
  readonly kind: OrganisationKind
}

/** Mirror of the database rule: may a role of this kind be held by this organisation kind?
 * A committee role is a seat that DSCC and Police users may take too (X3.4). */
export function roleFits(role: RoleKind, org: OrganisationKind): boolean {
  if (role === 'COMMITTEE') return org === 'COMMITTEE' || org === 'DSCC' || org === 'POLICE'
  return role === org || (role === 'SYSTEM' && org === 'DSCC')
}
export type Office = S['Office']
export type RoleBrief = S['RoleBrief']
export type Role = S['Role']
export type Permission = Omit<S['Permission'], 'kind'> & { readonly kind: PermissionKind }
export type Assignment = Omit<S['Assignment'], 'status'> & {
  readonly status: 'ACTIVE' | 'ENDED' | 'FUTURE'
}
export type UserRow = Omit<S['UserAdmin'], 'posting_office' | 'roles' | 'organisation'> & {
  readonly organisation: OrganisationBrief
  readonly posting_office: OfficeBrief | null
  readonly roles: Assignment[]
}
export type LoginEvent = Omit<S['LoginEvent'], 'user'> & {
  readonly user: { id: string; email: string; full_name_bn: string; full_name_en: string } | null
}

/** One role assignment as edited in a form (ids are strings; empty list for ALL). */
export interface AssignmentDraft {
  role_id: string
  scope_type: ScopeType
  scope_ids: string[]
  valid_from: string
  valid_to: string
}

/** The scopes a role assignment or a role's default zones may take in the editors (X10.1). */
export const SCOPE_TYPES: ScopeType[] = ['ALL', 'OP_ZONE', 'WARD', 'OFFICE']

export const EMPTY_ASSIGNMENT: AssignmentDraft = {
  role_id: '',
  scope_type: 'ALL',
  scope_ids: [],
  valid_from: '',
  valid_to: '',
}

export type AssignmentError = 'role' | 'scopeIds' | 'period' | null

/** Client-side mirror of the server rules (the API remains the authority). */
export function assignmentError(a: AssignmentDraft): AssignmentError {
  if (!a.role_id) return 'role'
  if ((a.scope_type === 'ALL') !== (a.scope_ids.length === 0)) return 'scopeIds'
  if (a.valid_from && a.valid_to && a.valid_to < a.valid_from) return 'period'
  return null
}

export function assignmentBody(a: AssignmentDraft) {
  return {
    role_id: a.role_id,
    scope_type: a.scope_type,
    scope_ids: a.scope_ids,
    valid_from: a.valid_from || null,
    valid_to: a.valid_to || null,
  }
}

/** Permission codes added to / removed from a role, for the confirmation before saving. */
export function permissionDiff(before: ReadonlySet<string>, after: ReadonlySet<string>) {
  return {
    added: [...after].filter((c) => !before.has(c)).sort(),
    removed: [...before].filter((c) => !after.has(c)).sort(),
  }
}

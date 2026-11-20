export const AUDIT_ACTIONS = [
  'CREATE',
  'UPDATE',
  'DELETE',
  'APPROVE',
  'REJECT',
  'RETURN',
  'ESCALATE',
  'SUBMIT',
  'ISSUE',
  'CANCEL',
  'SUSPEND',
  'REINSTATE',
  'PAYMENT',
  'REFUND',
  'VIEW_SENSITIVE',
  'EXPORT',
  'LOGIN',
  'LOGOUT',
  'CONFIG_CHANGE',
  'IMPORT',
] as const
export type AuditAction = (typeof AUDIT_ACTIONS)[number]

export interface AuditLogRow {
  id: number
  at: string
  actor: { id: string; email: string } | null
  actor_type: 'USER' | 'CITIZEN' | 'SYSTEM'
  action: AuditAction
  entity: string
  entity_id: string
  ip: string | null
  request_id: string
}

export interface AuditLogDetail extends AuditLogRow {
  before: Record<string, unknown> | null
  after: Record<string, unknown> | null
  user_agent: string
}

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface AuditFilterValues {
  entity: string
  entity_id: string
  actor: string
  action: string
  date_from: string
  date_to: string
}

export const EMPTY_FILTERS: AuditFilterValues = {
  entity: '',
  entity_id: '',
  actor: '',
  action: '',
  date_from: '',
  date_to: '',
}

export const PAGE_SIZE = 25

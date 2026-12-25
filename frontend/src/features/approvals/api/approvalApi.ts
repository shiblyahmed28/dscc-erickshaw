import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { Paginated } from '@/features/applications/types'
import type {
  ApprovalTask,
  ApprovalTaskDetail,
  EscalationTarget,
  Policy,
  PolicyIssue,
  PolicyOptions,
  PolicyStep,
  ReassignTarget,
  TaskCounts,
  TaskView,
  WorkflowProgress,
} from '../types'

const ROOT = '/workflow'

export interface TaskFilters {
  sla: '' | 'GREEN' | 'AMBER' | 'RED'
  type: string
  q: string
  /** A step number (a station of the Path dashboard's transit line opens the inbox at it). */
  step?: string
  /** `OPEN` is pending and escalated (the Path inbox's "all"). */
  state?: string
  /** A due date, YYYY-MM-DD. */
  due_on?: string
}
export const EMPTY_TASK_FILTERS: TaskFilters = { sla: '', type: '', q: '' }

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && String(v).trim() !== '') p.set(k, String(v).trim())
  }
  return p.toString()
}

export function useTasks(view: TaskView, filters: TaskFilters, page: number) {
  return useQuery({
    queryKey: ['approvals', 'tasks', view, filters, page],
    queryFn: () =>
      apiFetch<Paginated<ApprovalTask>>(
        `${ROOT}/approval-tasks/?${qs({ view, ...filters, page, page_size: 25 })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

export function useTask(id: string | undefined) {
  return useQuery({
    queryKey: ['approvals', 'task', id],
    queryFn: () => apiFetch<ApprovalTaskDetail>(`${ROOT}/approval-tasks/${id}/`),
    enabled: !!id,
    refetchOnWindowFocus: false,
  })
}

/** Numbers for the sidebar badge; refreshed every minute while the page is open. */
export function useTaskCounts(enabled = true) {
  return useQuery({
    queryKey: ['approvals', 'counts'],
    queryFn: () => apiFetch<TaskCounts>(`${ROOT}/approval-tasks/counts/`),
    enabled,
    refetchInterval: 60_000,
  })
}

export type TaskAction =
  | 'claim'
  | 'release'
  | 'approve'
  | 'countersign'
  | 'reject'
  | 'return'
  | 'clarify'
  | 'escalate'
  | 'reassign'

export function useTaskAction(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { action: TaskAction; body?: unknown }) =>
      apiFetch<ApprovalTaskDetail>(`${ROOT}/approval-tasks/${id}/${b.action}/`, {
        method: 'POST',
        body: b.body ?? {},
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['approvals'] })
      await qc.invalidateQueries({ queryKey: ['applications'] })
    },
  })
}

export function useEscalationTargets(id: string, enabled: boolean) {
  return useQuery({
    queryKey: ['approvals', 'targets', id],
    queryFn: () => apiFetch<EscalationTarget[]>(`${ROOT}/approval-tasks/${id}/escalation-targets/`),
    enabled,
  })
}

export function useReassignTargets(id: string, enabled: boolean) {
  return useQuery({
    queryKey: ['approvals', 'reassign-targets', id],
    queryFn: () => apiFetch<ReassignTarget[]>(`${ROOT}/approval-tasks/${id}/reassign-targets/`),
    enabled,
  })
}

export function useWorkflowProgress(applicationId: string | undefined) {
  return useQuery({
    queryKey: ['approvals', 'progress', applicationId],
    queryFn: () => apiFetch<WorkflowProgress>(`${ROOT}/applications/${applicationId}/workflow/`),
    enabled: !!applicationId,
  })
}

/** The counter's record of an answer given in person. */
export function useAnswerForApplicant(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { id: string; answer: string }) =>
      apiFetch(`${ROOT}/applications/${applicationId}/clarifications/${b.id}/answer/`, {
        method: 'POST',
        body: { answer: b.answer, file_ids: [] },
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['approvals'] })
      await qc.invalidateQueries({ queryKey: ['applications'] })
    },
  })
}

export function useVerifyDocument(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { docId: string; status: 'VERIFIED' | 'REJECTED'; remarks?: string }) =>
      apiFetch(`${ROOT}/applications/${applicationId}/documents/${b.docId}/verify/`, {
        method: 'POST',
        body: { status: b.status, remarks: b.remarks ?? '' },
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['applications'] })
      await qc.invalidateQueries({ queryKey: ['approvals'] })
    },
  })
}

export function useVerifyApplicant(applicationId: string, kind: 'verify-nid' | 'verify-link') {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () =>
      apiFetch(`${ROOT}/applications/${applicationId}/${kind}/`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['approvals'] }),
  })
}

// ------------------------------------------------------------------ policies

export function usePolicies() {
  return useQuery({
    queryKey: ['approvals', 'policies'],
    queryFn: () => apiFetch<Policy[]>(`${ROOT}/policies/`),
  })
}

export function usePolicyOptions() {
  return useQuery({
    queryKey: ['approvals', 'policy-options'],
    queryFn: () => apiFetch<PolicyOptions>(`${ROOT}/policies/roles/`),
    staleTime: 5 * 60_000,
  })
}

export function useValidatePolicy() {
  return useMutation({
    mutationFn: (steps: PolicyStep[]) =>
      apiFetch<{ valid: boolean; issues: PolicyIssue[] }>(`${ROOT}/policies/validate/`, {
        method: 'POST',
        body: { steps },
      }),
  })
}

export interface PolicyBody {
  application_type: string
  op_zone: string | null
  name_bn: string
  name_en: string
  is_active: boolean
  steps: PolicyStep[]
}

export function useSavePolicy() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { id?: string; body: PolicyBody }) =>
      apiFetch<Policy>(b.id ? `${ROOT}/policies/${b.id}/` : `${ROOT}/policies/`, {
        method: b.id ? 'PUT' : 'POST',
        body: b.body,
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['approvals', 'policies'] }),
  })
}

export function useSetPolicyActive() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { id: string; active: boolean }) =>
      apiFetch<Policy>(`${ROOT}/policies/${b.id}/${b.active ? 'activate' : 'deactivate'}/`, {
        method: 'POST',
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['approvals', 'policies'] }),
  })
}

// ------------------------------------------------------------------ the DSCC review panels (W7.1)

export interface StaffTracker {
  state: string
  /** X9.4: the same next-step answer the citizen sees, and who is waited for since when */
  next_step: { code: string; title_bn: string; title_en: string; blocking_party: string }
  waiting_for: { party: 'CITIZEN' | 'DSCC' | 'POLICE' | 'COMMITTEE' | 'NONE'; since: string | null }
  clock: {
    formally_received_on: string | null
    legal_due_on: string | null
    days_left: number | null
    sla_days: number
  }
  history: {
    state: string
    label: { bn: string; en: string }
    at: string
    actor?: string
    actor_bn?: string
    note?: string
  }[]
  checks?: { code: string; status: 'PASS' | 'WARN' | 'FAIL' | 'SKIPPED'; run_at: string }[]
}

export interface GarageOption {
  id: string
  garage_no: string
  name_bn: string
  name_en: string
  ward_number: number
  zone_code: string
  zone_colour: string
}

export function useStaffTracker(applicationId: string | undefined) {
  return useQuery({
    queryKey: ['approvals', 'tracker', applicationId],
    queryFn: () => apiFetch<StaffTracker>(`${ROOT}/applications/${applicationId}/tracker/`),
    enabled: !!applicationId,
  })
}

export function useRecheck(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () =>
      apiFetch(`${ROOT}/applications/${applicationId}/recheck/`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['approvals'] }),
  })
}

export function useGarageOptions(applicationId: string, enabled: boolean, q = '') {
  const term = q.trim()
  return useQuery({
    queryKey: ['approvals', 'garage-options', applicationId, term],
    queryFn: () =>
      apiFetch<GarageOption[]>(
        `${ROOT}/applications/${applicationId}/garage-options/${term ? `?q=${encodeURIComponent(term)}` : ''}`,
      ),
    enabled,
  })
}

export function useChangeGarage(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { garage: string; reason: string }) =>
      apiFetch(`${ROOT}/applications/${applicationId}/garage/`, { method: 'POST', body }),
    onSuccess: () => qc.invalidateQueries(),
  })
}

// ------------------------------------------------------------------ the document handover (W7.2)

export interface HandoverRow {
  id: string
  status: 'STARTED' | 'DELIVERED' | 'CANCELLED'
  channel: 'EMAIL' | 'SMS'
  target_hint: string
  started_at: string
  started_by: string
  started_by_bn?: string
  resend_count: number
  wrong_tries: number
  items: string[]
  other_items: string
  delivered_at: string | null
  delivered_by: string
  delivered_by_bn?: string
}

export interface HandoverState {
  ready: boolean
  can_start: boolean
  delivered: boolean
  collection: {
    state: 'NONE' | 'PARTIAL' | 'COMPLETE'
    missing: ('PLATE' | 'CARD' | 'BLUE_BOOK')[]
    delivered_items: ('PLATE' | 'CARD' | 'BLUE_BOOK')[]
  }
  contacts: { EMAIL: string | null; SMS: string | null }
  items_available: ('PLATE' | 'CARD' | 'BLUE_BOOK')[]
  /** The application this collection belongs to: the registration's own, or a duplicate's. */
  application_id?: string | null
  application_no?: string
  current: HandoverRow | null
  log: HandoverRow[]
}

export function useHandover(registrationId: string | null | undefined) {
  return useQuery({
    queryKey: ['approvals', 'handover', registrationId],
    queryFn: () => apiFetch<HandoverState>(`/fleet/registrations/${registrationId}/handover/`),
    enabled: !!registrationId,
  })
}

export function useHandoverAction(registrationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (v: {
      action: 'start' | 'resend' | 'verify' | 'cancel'
      body?: Record<string, unknown>
    }) =>
      apiFetch<HandoverState>(`/fleet/registrations/${registrationId}/handover/${v.action}/`, {
        method: 'POST',
        body: v.body ?? {},
      }),
    onSuccess: () => qc.invalidateQueries(),
  })
}

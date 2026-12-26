import type { ChassisReview } from '@/features/applications/types'
import type { FitnessSummary } from '@/features/fitness/types'

export type TaskView = 'mine' | 'unclaimed' | 'all'
export type SlaState = 'GREEN' | 'AMBER' | 'RED'
export type TaskStatus =
  'PENDING' | 'APPROVED' | 'REJECTED' | 'RETURNED' | 'SKIPPED' | 'ESCALATED' | 'CANCELLED'

export interface PersonRef {
  id: string
  name_bn: string
  name_en: string
}

export interface TaskApplication {
  id: string
  application_no: string
  type: string
  state: string
  channel: string
  flags: string[]
  op_zone_code: string | null
  colour_hex: string | null
  owner_name_bn: string
  owner_name_en: string
  chassis_no: string
  sla_due_on: string | null
}

export interface TaskStep {
  step_no: number
  name_bn: string
  name_en: string
  role_code: string
  role_name_bn: string
  role_name_en: string
  mode: string
  gates: string[]
  is_final: boolean
  allow_reject: boolean
}

export interface ApprovalTask {
  id: string
  application: TaskApplication
  step: TaskStep
  status: TaskStatus
  assignee_user: PersonRef | null
  claimed_by: PersonRef | null
  claimed_until: string | null
  claimed_by_me: boolean
  due_on: string | null
  sla_state: SlaState
  paused: boolean
  can_act: boolean
  can_verify?: boolean
  decided_at: string | null
  comment: string
  created_at: string
}

export interface GateFailure {
  gate: string
  message_bn: string
  message_en: string
}

export interface Clarification {
  id: string
  question: string
  asked_by: PersonRef | null
  created_at: string
  answer: string
  answered_at: string | null
}

export interface EscalationRow {
  id: string
  from_user: PersonRef
  to_user: PersonRef
  reason: string
  created_at: string
}

export interface ApprovalTaskDetail extends ApprovalTask {
  gate_failures: GateFailure[]
  open_clarification: Clarification | null
  escalations: EscalationRow[]
  can_escalate: boolean
  can_reassign: boolean
  fitness: FitnessSummary | null
  limits: TaskLimits | null
  chassis_review: ChassisReview | null
  /** The shortest reason a rejection may carry (a DSCC setting). */
  reject_min_chars: number
}

/** Per-NID limit and zone quota on a NEW/REGULARISE task (docs/BUSINESS_RULES.md §6). */
export interface TaskLimits {
  nid: null | {
    count: number
    limit: number
    mode: 'WARN' | 'BLOCK'
    exceeds: boolean
    breakdown: {
      registered: number
      approved: number
      open: number
      declared: number
      other_cc: number
    }
    /** X2.6: registrations per other city corporation (national hub) */
    cities: Record<string, number>
    hub_ok: boolean
    hub_warning: boolean
    ack_required: boolean
  }
  quota: null | { used: number; quota: number | null; full: boolean }
  /** The zone the plate will be issued in: the garage's, by the ZONE_SOURCE setting (B-126). */
  plate_zone?: string | null
  acknowledged: boolean
}

export interface TaskCounts {
  mine: number
  unclaimed: number
  overdue: number
}

export interface EscalationTarget {
  user_id: string
  name_bn: string
  name_en: string
  role_code: string
  role_name_bn: string
  role_name_en: string
  rank: number
}

export interface ReassignTarget {
  user_id: string
  name_bn: string
  name_en: string
}

export interface ProgressTask {
  id: string
  status: TaskStatus
  sla_state: SlaState
  due_on: string | null
  decided_at: string | null
  decided_by: PersonRef | null
  assignee: PersonRef | null
  comment: string
}

export interface ProgressStep {
  step_no: number
  name_bn: string
  name_en: string
  role_code: string
  role_name_bn: string
  role_name_en: string
  mode: string
  status: 'PENDING' | 'ACTIVE' | 'DONE' | 'CANCELLED'
  is_final: boolean
  gates: string[]
  tasks: ProgressTask[]
}

export interface WorkflowProgress {
  steps: ProgressStep[]
  clarifications: Array<{
    id: string
    question: string
    asked_at: string
    answer: string
    answered_at: string | null
    answer_files: string[]
  }>
  restart_step_no: number | null
}

// ------------------------------------------------------------------ policies

export type StepMode = 'ANY_ONE' | 'ALL' | 'MIN_N'

export interface PolicyStep {
  id?: string
  step_no: number
  name_bn: string
  name_en: string
  role: string // role code
  role_code?: string
  role_name_bn?: string
  role_name_en?: string
  mode: StepMode
  min_approvals: number
  sla_working_days: number
  gates: string[]
  allow_reject: boolean
}

export interface Policy {
  id: string
  application_type: string
  op_zone: string | null
  zone_code: string | null
  version: number
  is_active: boolean
  name_bn: string
  name_en: string
  steps: PolicyStep[]
}

export interface PolicyIssue {
  code: string
  step: number | null
  message_bn: string
  message_en: string
}

export interface PolicyOptions {
  roles: Array<{ id: string; code: string; name_bn: string; name_en: string; rank: number }>
  gates: string[]
}

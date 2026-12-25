export type AppealDecision = 'UPHELD' | 'OVERTURNED' | ''

export interface Appeal {
  id: string
  appeal_no: string
  application_id: string
  application_no: string
  application_type: string
  owner_name: { bn: string; en: string }
  reason_bn: string
  reason_en: string
  grounds: string
  file_ids: string[]
  filed_on: string
  deadline_on: string
  appeal_deadline: string
  rejected_by_name: { bn: string; en: string } | null
  decision: AppealDecision
  decision_note: string
  decided_by_name: { bn: string; en: string } | null
  decided_at: string | null
  can_decide: boolean
  has_letter: boolean
  created_at: string
}

export interface Paged<T> {
  count: number
  results: T[]
}

/** What the applicant sees about their own rejection and appeal. */
export interface CitizenAppealState {
  can_appeal: boolean
  deadline: string | null
  has_rejection_letter: boolean
  reason_bn?: string
  reason_en?: string
  appeal: null | {
    appeal_no: string
    filed_on: string
    decision: AppealDecision
    decision_note: string
    has_letter: boolean
  }
}

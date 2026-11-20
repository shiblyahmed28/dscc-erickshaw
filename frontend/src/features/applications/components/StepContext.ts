import type { Draft, FormData, StepInfo } from '../types'

/** What the wizard hands to each step. */
export interface StepProps {
  draft: Draft
  /** The step's data: what was edited locally, else what the server has saved. */
  value: FormData
  info: StepInfo | undefined
  saving: boolean
  /** Change the step's data; `save: true` stores it on the server at once (warnings come back). */
  onChange: (data: FormData, opts?: { save?: boolean }) => void
}

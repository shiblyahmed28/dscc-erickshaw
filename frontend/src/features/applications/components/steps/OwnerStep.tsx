import { PersonEntry } from '../PersonEntry'
import type { PersonBody } from '@/features/person/types'
import { StepMessages } from '../Messages'
import type { StepProps } from '../StepContext'

export function OwnerStep({ draft, value, info, saving, onChange }: StepProps) {
  // the buyer gave these when the form was sold: they are not typed twice (X11, I-46)
  const known = Object.fromEntries(
    Object.entries(draft.basic).filter(([, v]) => Boolean(v)),
  ) as Partial<PersonBody>
  return (
    <div className="grid gap-3">
      <PersonEntry
        value={value.mode ? value : undefined}
        requireAddress
        prefill={known}
        saving={saving}
        onChange={(block) => onChange(block ?? {}, { save: block !== null })}
      />
      {info?.saved ? <StepMessages errors={info.errors} warnings={info.warnings} /> : null}
    </div>
  )
}

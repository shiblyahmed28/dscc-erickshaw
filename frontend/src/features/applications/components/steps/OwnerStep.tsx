import { PersonEntry } from '../PersonEntry'
import { StepMessages } from '../Messages'
import type { StepProps } from '../StepContext'

export function OwnerStep({ value, info, saving, onChange }: StepProps) {
  return (
    <div className="grid gap-3">
      <PersonEntry
        value={value.mode ? value : undefined}
        requireAddress
        saving={saving}
        onChange={(block) => onChange(block ?? {}, { save: block !== null })}
      />
      {info?.saved ? <StepMessages errors={info.errors} warnings={info.warnings} /> : null}
    </div>
  )
}

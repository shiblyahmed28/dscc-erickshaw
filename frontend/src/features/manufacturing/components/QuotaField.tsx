import { Field } from '@/features/iam/components/fields'
import { Input } from '@/shared/components/ui/input'

export function QuotaField({
  label,
  value,
  onChange,
}: {
  label: string
  value: string
  onChange: (v: string) => void
}) {
  return (
    <Field label={label}>
      {(id) => (
        <Input
          id={id}
          inputMode="numeric"
          maxLength={7}
          className="min-h-11 max-w-48"
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </Field>
  )
}

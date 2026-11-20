import { useId, type ComponentProps, type ReactNode } from 'react'
import { Input } from '@/shared/components/ui/input'
import { Label } from '@/shared/components/ui/label'
import { cn } from '@/shared/utils/cn'

export const selectClass =
  'min-h-11 w-full rounded-md border border-line bg-surface px-2 text-ink disabled:opacity-60'

interface FieldProps {
  label: string
  error?: string | undefined
  hint?: string
  children: (id: string, describedBy: string | undefined) => ReactNode
  className?: string
}

/** Label + control + hint/error wired for accessibility. */
export function Field({ label, error, hint, children, className }: FieldProps) {
  const id = useId()
  const note = error ?? hint
  const describedBy = note ? `${id}-note` : undefined
  return (
    <div className={cn('grid content-start gap-1', className)}>
      <Label htmlFor={id}>{label}</Label>
      {children(id, describedBy)}
      {note ? (
        <p
          id={`${id}-note`}
          role={error ? 'alert' : undefined}
          className={cn('m-0 text-[12.5px]', error ? 'text-bad' : 'text-muted')}
        >
          {note}
        </p>
      ) : null}
    </div>
  )
}

export function TextField({
  label,
  error,
  hint,
  className,
  ...input
}: {
  label: string
  error?: string | undefined
  hint?: string
  className?: string
} & ComponentProps<'input'>) {
  return (
    <Field label={label} error={error} {...(hint ? { hint } : {})} className={className ?? ''}>
      {(id, describedBy) => (
        <Input
          id={id}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className="h-11"
          {...input}
        />
      )}
    </Field>
  )
}

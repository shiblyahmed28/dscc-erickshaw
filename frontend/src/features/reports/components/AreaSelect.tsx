import { useId } from 'react'

export type AreaOption = { id: string; label: string }

/** Pick several zones or wards from a list; the value is the comma-separated ids a saved report
 * keeps. Nothing selected means no filter. */
export function AreaSelect({
  label,
  hint,
  options,
  value,
  onChange,
}: {
  label: string
  hint: string
  options: AreaOption[]
  value: string
  onChange: (value: string) => void
}) {
  const id = useId()
  const selected = value ? value.split(',') : []
  return (
    <div className="grid gap-1 text-sm">
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        multiple
        size={5}
        aria-describedby={`${id}-hint`}
        className="rounded-md border border-line bg-canvas px-3 py-1"
        value={selected}
        onChange={(event) =>
          onChange(Array.from(event.target.selectedOptions, (option) => option.value).join(','))
        }
      >
        {options.map((option) => (
          <option key={option.id} value={option.id}>
            {option.label}
          </option>
        ))}
      </select>
      <span id={`${id}-hint`} className="text-xs text-muted">
        {hint}
      </span>
    </div>
  )
}

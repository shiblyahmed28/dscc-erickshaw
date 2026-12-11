import { Search } from 'lucide-react'
import { useId, type FormEvent } from 'react'
import { Button } from '@/shared/components/ui/button'

export type SentenceField =
  | {
      kind: 'text'
      key: string
      label: string
      value: string
      onChange: (value: string) => void
    }
  | {
      kind: 'select'
      key: string
      label: string
      value: string
      onChange: (value: string) => void
      /** What the empty value reads as ("all zones"). */
      any: string
      options: { value: string; label: string }[]
    }
  | {
      kind: 'check'
      key: string
      label: string
      value: boolean
      onChange: (value: boolean) => void
    }

/** The nothi register's filter, set as a sentence: "show … where <word> <choice> …". It takes and
 * gives exactly what the page's own filter form does (the same draft state, the same submit), so
 * the query it produces is the one the form produces. */
export function FilterSentence({
  lead,
  fields,
  applyLabel,
  onApply,
}: {
  lead: string
  fields: SentenceField[]
  applyLabel: string
  onApply: (e: FormEvent) => void
}) {
  const id = useId()
  return (
    <form
      onSubmit={onApply}
      data-slot="filter-sentence"
      className="my-1 flex flex-wrap items-center gap-x-2 gap-y-1.5 text-[0.92rem] text-muted"
    >
      <span>{lead}</span>
      {fields.map((f) => {
        const fid = `${id}-${f.key}`
        if (f.kind === 'check')
          return (
            <label key={f.key} className="inline-flex min-h-11 items-center gap-1.5">
              <input
                type="checkbox"
                checked={f.value}
                onChange={(e) => f.onChange(e.target.checked)}
              />
              {f.label}
            </label>
          )
        return (
          <span key={f.key} className="inline-flex items-center gap-1.5">
            <label htmlFor={fid}>{f.label}</label>
            {f.kind === 'select' ? (
              <select
                id={fid}
                value={f.value}
                onChange={(e) => f.onChange(e.target.value)}
                className="min-h-11 rounded-[2px] border border-line-strong bg-surface px-2 text-ink"
              >
                <option value="">{f.any}</option>
                {f.options.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            ) : (
              <input
                id={fid}
                type="text"
                autoComplete="off"
                value={f.value}
                onChange={(e) => f.onChange(e.target.value)}
                className="min-h-11 w-56 max-w-full rounded-[2px] border border-line-strong bg-surface px-2 text-ink"
              />
            )}
          </span>
        )
      })}
      <Button type="submit" className="min-h-11">
        <Search aria-hidden />
        {applyLabel}
      </Button>
    </form>
  )
}

import { useState } from 'react'
import { TextField } from '@/features/iam/components/fields'
import { pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { usePersonList, EMPTY_FILTERS } from '../api/personApi'
import type { PersonRow } from '../types'

interface Props {
  label: string
  /** `drivers` restricts to people with a driver profile, `owners` to owners, `persons` to all. */
  kind: 'owners' | 'drivers' | 'persons'
  onPick: (person: PersonRow) => void
  emptyText: string
}

/** Search-and-pick a person by name, number, mobile or the last 4 NID digits (never a full NID). */
export function PersonPicker({ label, kind, onPick, emptyText }: Props) {
  const lang = useLang()
  const [q, setQ] = useState('')
  const term = q.trim()
  const list = usePersonList(kind, { ...EMPTY_FILTERS, q: term }, 1)
  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)
  const rows = term.length >= 2 ? (list.data?.results ?? []) : []
  return (
    <div className="grid gap-2">
      <TextField
        label={label}
        value={q}
        autoComplete="off"
        onChange={(e) => setQ(e.target.value)}
      />
      {term.length >= 2 ? (
        rows.length > 0 ? (
          <ul className="m-0 grid max-h-56 list-none gap-1 overflow-auto p-0" aria-label={label}>
            {rows.map((p) => (
              <li key={p.id}>
                <button
                  type="button"
                  className="flex min-h-11 w-full flex-wrap items-center gap-2 rounded-md border border-line bg-surface px-3 text-start hover:bg-soft"
                  onClick={() => onPick(p)}
                >
                  <span className="font-semibold">
                    {pickLang(p as unknown as Record<string, unknown>, 'name', lang)}
                  </span>
                  <span dir="ltr" className="font-mono text-xs text-muted">
                    {digits(p.nid_masked) || '—'}
                  </span>
                  {p.owner_no ? <span className="text-xs">{digits(p.owner_no)}</span> : null}
                  {p.driver_no ? <span className="text-xs">{digits(p.driver_no)}</span> : null}
                </button>
              </li>
            ))}
          </ul>
        ) : list.isFetching ? null : (
          <p className="m-0 text-sm text-muted">{emptyText}</p>
        )
      ) : null}
    </div>
  )
}

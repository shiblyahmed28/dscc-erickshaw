import { SlidersHorizontal, X } from 'lucide-react'
import { type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
  SheetTrigger,
} from '@/shared/components/ui/sheet'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'

export interface FacetGroup {
  key: string
  label: string
  value: string
  options: { value: string; label: string; count?: number }[]
  onChange: (value: string) => void
}

/** The facet column: for each group a list of choices with the number of rows each gives. A
 * choice applies at once (the page's own filter state changes, so the query is the form's). */
function FacetList({ groups }: { groups: FacetGroup[] }) {
  const lang = useLang()
  const { t } = useTranslation('common')
  return (
    <div className="grid gap-4" data-slot="facet-column">
      {groups.map((g) => (
        <fieldset key={g.key} className="m-0 grid gap-0.5 border-0 p-0">
          <legend className="mb-1 p-0 text-[0.82rem] font-semibold text-muted">{g.label}</legend>
          <button
            type="button"
            aria-pressed={g.value === ''}
            onClick={() => g.onChange('')}
            className={cn(
              'flex min-h-11 items-center justify-between gap-2 rounded-[var(--radius)] border-0 bg-transparent px-2 text-start text-[0.9rem]',
              g.value === '' && 'bg-soft font-semibold',
            )}
          >
            {t('poth.facet.any')}
          </button>
          {g.options.map((o) => (
            <button
              key={o.value}
              type="button"
              aria-pressed={g.value === o.value}
              onClick={() => g.onChange(g.value === o.value ? '' : o.value)}
              className={cn(
                'flex min-h-11 items-center justify-between gap-2 rounded-[var(--radius)] border-0 bg-transparent px-2 text-start text-[0.9rem]',
                g.value === o.value && 'bg-soft font-semibold',
              )}
            >
              <span>{o.label}</span>
              {o.count !== undefined ? (
                <span className="text-[0.78rem] text-muted" data-slot="facet-count">
                  {formatNumber(o.count, lang)}
                </span>
              ) : null}
            </button>
          ))}
        </fieldset>
      ))}
    </div>
  )
}

/** Applied filters as chips above the table, each with ✕ to take it off. */
export function FilterChips({ groups }: { groups: FacetGroup[] }) {
  const { t } = useTranslation('common')
  const on = groups.filter((g) => g.value !== '')
  if (on.length === 0) return null
  return (
    <ul className="m-0 flex list-none flex-wrap gap-1.5 p-0" aria-label={t('poth.facet.applied')}>
      {on.map((g) => (
        <li key={g.key}>
          <button
            type="button"
            onClick={() => g.onChange('')}
            aria-label={`${t('poth.facet.remove')}: ${g.label}`}
            className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-ink bg-surface px-3 text-[0.85rem]"
          >
            {g.label}: <b>{g.options.find((o) => o.value === g.value)?.label ?? g.value}</b>
            <X aria-hidden className="size-3.5" />
          </button>
        </li>
      ))}
    </ul>
  )
}

/** A register under Path (X12.5): the facet column on the left (a "ফিল্টার" sheet on a phone),
 * the chips of what is applied, a column chooser, and the table. */
export function FacetShell({
  groups,
  columns,
  hidden,
  onHidden,
  children,
}: {
  groups: FacetGroup[]
  /** Columns the user may hide (the first one stays). */
  columns?: { id: string; label: string }[]
  hidden?: string[]
  onHidden?: (hidden: string[]) => void
  children: ReactNode
}) {
  const { t } = useTranslation('common')
  const applied = groups.filter((g) => g.value !== '').length
  return (
    <div className="grid gap-3 lg:grid-cols-[230px_minmax(0,1fr)]" data-slot="facet-shell">
      <aside
        aria-label={t('poth.facet.title')}
        className="hidden content-start rounded-[var(--radius)] border border-line bg-surface p-3 lg:block"
      >
        <FacetList groups={groups} />
      </aside>
      <div className="grid min-w-0 content-start gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Sheet>
            <SheetTrigger asChild>
              <Button variant="outline" className="min-h-11 lg:hidden">
                <SlidersHorizontal aria-hidden />
                {t('poth.facet.button')}
                {applied > 0 ? ` (${applied})` : ''}
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="w-[min(88vw,22rem)] overflow-y-auto p-4">
              <SheetTitle>{t('poth.facet.title')}</SheetTitle>
              <SheetDescription className="sr-only">{t('poth.facet.title')}</SheetDescription>
              <FacetList groups={groups} />
            </SheetContent>
          </Sheet>
          <FilterChips groups={groups} />
          {columns && onHidden ? (
            <details className="relative ms-auto">
              <summary className="inline-flex min-h-11 cursor-pointer items-center rounded-[var(--radius)] border border-line-strong bg-surface px-3 text-[0.85rem]">
                {t('poth.facet.columns')}
              </summary>
              <div className="absolute end-0 z-20 mt-1 grid min-w-48 gap-0.5 rounded-[var(--radius)] border border-line bg-surface p-2 shadow-md">
                {columns.map((c, i) => (
                  <label key={c.id} className="flex min-h-11 items-center gap-2 text-[0.88rem]">
                    <input
                      type="checkbox"
                      disabled={i === 0}
                      checked={!hidden?.includes(c.id)}
                      onChange={(e) =>
                        onHidden(
                          e.target.checked
                            ? (hidden ?? []).filter((h) => h !== c.id)
                            : [...(hidden ?? []), c.id],
                        )
                      }
                    />
                    {c.label}
                  </label>
                ))}
              </div>
            </details>
          ) : null}
        </div>
        {children}
      </div>
    </div>
  )
}

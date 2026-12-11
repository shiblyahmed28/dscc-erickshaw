import { Search } from 'lucide-react'
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import {
  looksLikeNid,
  nidDigits,
  SEARCH_MIN,
  useNidSearch,
  useTextSearch,
} from '@/features/profiles/api/profileApi'
import type { SearchResults } from '@/features/profiles/types'
import { Dialog, DialogContent, DialogTitle } from '@/shared/components/ui/dialog'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'

interface Hit {
  key: string
  group: 'pages' | 'persons' | 'vehicles' | 'applications'
  label: string
  detail: string
  link: string
}

function flatten(r: SearchResults | undefined, lang: 'bn' | 'en'): Hit[] {
  if (!r) return []
  const hits: Hit[] = []
  for (const p of r.persons)
    hits.push({
      key: `p-${p.id}`,
      group: 'persons',
      label: (lang === 'bn' ? p.name_bn : p.name_en || p.name_bn) || p.name_bn,
      detail: [p.owner_no, p.driver_no, p.nid].filter(Boolean).join(' · '),
      link: p.link,
    })
  for (const v of r.vehicles)
    hits.push({
      key: `v-${v.id}`,
      group: 'vehicles',
      label: v.chassis_no,
      detail: [lang === 'bn' ? v.plate_no_bn : v.plate_no_en, v.motor_no, v.zone]
        .filter(Boolean)
        .join(' · '),
      link: v.link,
    })
  for (const a of r.applications)
    hits.push({
      key: `a-${a.id}`,
      group: 'applications',
      label: a.application_no,
      detail: a.state,
      link: a.link,
    })
  return hits
}

/** A page of the menu the palette can jump to (X12.3; the nothi and poth shells pass them). */
export interface PageEntry {
  key: string
  label: string
  path: string
}

/** Top-bar search (click or Ctrl/⌘+K). A full NID is sent in a request body, never in the address.
 * With `pages` it also finds the menu's pages by name; `variant="bar"` is the button of a dark bar. */
export function GlobalSearch({
  pages,
  variant = 'default',
}: {
  pages?: PageEntry[]
  variant?: 'default' | 'bar'
} = {}) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [debounced, setDebounced] = useState('')
  const [rawActive, setActive] = useState(0)
  const listId = useId()
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setOpen(true)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    const id = window.setTimeout(() => setDebounced(q), 250)
    return () => window.clearTimeout(id)
  }, [q])

  const term = debounced.trim()
  const isNid = looksLikeNid(term)
  const text = useTextSearch(debounced)
  const nid = useNidSearch()
  const { mutate: runNid, reset: resetNid } = nid
  useEffect(() => {
    if (isNid) runNid(nidDigits(term))
    else resetNid()
  }, [isNid, term, runNid, resetNid])

  const data = isNid ? nid.data : text.data
  const loading = isNid ? nid.isPending : text.isFetching
  const hits = useMemo(() => {
    const wanted = q.trim().toLowerCase()
    const pageHits: Hit[] =
      pages && wanted
        ? pages
            .filter((p) => p.label.toLowerCase().includes(wanted))
            .slice(0, 6)
            .map((p) => ({
              key: `pg-${p.key}`,
              group: 'pages' as const,
              label: p.label,
              detail: '',
              link: p.path,
            }))
        : []
    return [...pageHits, ...flatten(data, lang)]
  }, [data, lang, pages, q])
  const active = Math.min(rawActive, Math.max(hits.length - 1, 0))
  const tooShort = q.trim().length < SEARCH_MIN

  const go = (hit: Hit | undefined) => {
    if (!hit) return
    setOpen(false)
    setQ('')
    setDebounced('')
    void navigate(hit.link)
  }
  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActive((i) => Math.min(i + 1, hits.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      go(hits[active])
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        data-variant={variant}
        className="flex min-h-11 items-center gap-2 rounded-lg border border-line bg-surface px-3 text-sm text-muted print:hidden"
        aria-label={t('search.open')}
        aria-keyshortcuts="Control+K Meta+K"
      >
        <Search aria-hidden className="size-4" />
        <span className="max-[640px]:hidden">{t('search.button')}</span>
        <kbd className="rounded border border-line px-1 text-xs max-[640px]:hidden">Ctrl K</kbd>
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent
          className="top-[15%] translate-y-0 gap-3"
          onOpenAutoFocus={(e) => {
            e.preventDefault()
            inputRef.current?.focus()
          }}
        >
          <DialogTitle className="sr-only">{t('search.title')}</DialogTitle>
          <input
            ref={inputRef}
            value={q}
            onChange={(e) => {
              setQ(e.target.value)
              setActive(0)
            }}
            onKeyDown={onKeyDown}
            role="combobox"
            aria-expanded={hits.length > 0}
            aria-controls={listId}
            aria-activedescendant={hits[active] ? `${listId}-${active}` : undefined}
            aria-label={t('search.title')}
            placeholder={t('search.placeholder')}
            autoComplete="off"
            className="min-h-11 w-full rounded-lg border border-line bg-surface px-3"
          />
          <p className="m-0 text-xs text-muted" role="status">
            {tooShort && hits.length === 0
              ? t('search.hint', { n: formatNumber(SEARCH_MIN, lang) })
              : !tooShort && loading
                ? t('search.loading')
                : hits.length === 0
                  ? t('search.none')
                  : ''}
          </p>
          <ul
            id={listId}
            role="listbox"
            className="m-0 grid max-h-80 list-none gap-0.5 overflow-auto p-0"
          >
            {hits.map((hit, i) => {
              const header = i === 0 || hits[i - 1]?.group !== hit.group
              return (
                <li key={hit.key} role="presentation">
                  {header ? (
                    <div className="px-2 pt-2 pb-1 text-xs font-semibold text-muted">
                      {t(`search.group.${hit.group}`)}
                    </div>
                  ) : null}
                  <div
                    id={`${listId}-${i}`}
                    role="option"
                    aria-selected={i === active}
                    onMouseEnter={() => setActive(i)}
                    tabIndex={-1}
                    onClick={() => go(hit)}
                    onKeyDown={(e) => e.key === 'Enter' && go(hit)}
                    className={cn(
                      'flex min-h-11 cursor-pointer items-center justify-between gap-3 rounded-md px-2',
                      i === active && 'bg-soft',
                    )}
                  >
                    <span className="font-semibold">{hit.label}</span>
                    <span className="text-xs text-muted">{hit.detail}</span>
                  </div>
                </li>
              )
            })}
          </ul>
        </DialogContent>
      </Dialog>
    </>
  )
}

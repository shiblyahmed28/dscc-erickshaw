import { useEffect, useMemo, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { useFirstView } from '@/features/approvals/useFirstView'
import { useSearchParams } from 'react-router'
import { todayDhaka } from '@/features/settings/lib/dates'
import {
  EMPTY_TASK_FILTERS,
  useTaskCounts,
  useTasks,
  type TaskFilters,
} from '@/features/approvals/api/approvalApi'
import type { ApprovalTask, TaskView } from '@/features/approvals/types'
import { useAccess } from '@/shared/auth/useAccess'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, pickLang, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { ageDays } from './lib'
import { inboxKey } from './shortcuts'
import { TaskPane } from './TaskPane'
import { useNarrow } from './useNarrow'

type Chip = 'mine' | 'overdue' | 'today' | 'unclaimed' | 'all'
const CHIPS: Chip[] = ['mine', 'overdue', 'today', 'unclaimed', 'all']
const VIEW: Record<Chip, TaskView> = {
  mine: 'mine',
  overdue: 'mine',
  today: 'mine',
  unclaimed: 'unclaimed',
  all: 'all',
}

function asChip(v: string | null): Chip {
  return CHIPS.includes(v as Chip) ? (v as Chip) : 'mine'
}

/** `/approvals` under Path (X12.5): the list on the left, the selected task on the right with no
 * page change. The URL keeps the choice (`?selected=<task>&view=…`), so a link can be shared and
 * the back button steps back. Below 1000 px the list and the detail take turns. */
export function PothInbox() {
  const { t } = useTranslation('approvals')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const narrow = useNarrow(1000)
  const [params, setParams] = useSearchParams()
  const counts = useTaskCounts()
  const first = useFirstView(counts.data)
  const wanted = asChip(params.get('view') ?? first)
  // a chip this officer may not use is the officer's own list, not an empty one
  const chip: Chip = wanted === 'all' && !access.has('approval.view_all') ? 'mine' : wanted
  const selected = params.get('selected') ?? ''
  const q = params.get('q') ?? ''
  const type = params.get('type') ?? ''
  const step = params.get('step') ?? ''
  const page = Math.max(1, Number(params.get('page')) || 1)
  const filters: TaskFilters = {
    ...EMPTY_TASK_FILTERS,
    sla: chip === 'overdue' ? 'RED' : '',
    // "all" is every task still waiting, not the history of the decided ones
    state: chip === 'all' ? 'OPEN' : '',
    due_on: chip === 'today' ? todayDhaka() : '',
    type,
    q,
    step,
  }
  const tasks = useTasks(VIEW[chip], filters, page)
  const rows = useMemo(() => tasks.data?.results ?? [], [tasks.data])
  const total = tasks.data?.count ?? 0
  const available = CHIPS.filter((c) => c !== 'all' || access.has('approval.view_all'))

  const change = (next: Record<string, string>, replace = false) => {
    const p = new URLSearchParams(params)
    for (const [k, v] of Object.entries(next)) {
      if (v) p.set(k, v)
      else p.delete(k)
    }
    setParams(p, { replace })
  }
  const select = (id: string, replace = false) => change({ selected: id }, replace)

  // the list moves on by itself when the selected task leaves it (it was decided)
  const was = useRef<{ ids: string[]; at: number }>({ ids: [], at: -1 })
  useEffect(() => {
    const ids = rows.map((r) => r.id)
    const prev = was.current
    if (selected && prev.ids.includes(selected) && !ids.includes(selected) && !tasks.isFetching) {
      if (chip === 'unclaimed') {
        // it left the open-to-take list because it was claimed: keep it open, in the officer's own list
        change({ view: 'mine' }, true)
      } else {
        const next = ids[Math.min(Math.max(prev.at, 0), ids.length - 1)]
        change({ selected: next ?? '' }, true)
      }
    } else if (!selected && !narrow && ids.length > 0 && !tasks.isFetching) {
      change({ selected: ids[0] ?? '' }, true)
    }
    was.current = { ids, at: ids.indexOf(selected) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, selected, narrow, tasks.isFetching, chip])

  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      const key = inboxKey(e)
      if (!key) return
      const at = rows.findIndex((r) => r.id === selected)
      if (key === 'next' || key === 'previous') {
        // a form that is being filled in would be lost with the pane
        if (document.querySelector('[data-slot="action-bar"] form')) return
        const to = rows[at + (key === 'next' ? 1 : -1)] ?? (at < 0 ? rows[0] : undefined)
        if (to) {
          e.preventDefault()
          select(to.id)
        }
        return
      }
      const button = document.querySelector<HTMLButtonElement>(
        `[data-slot="action-bar"] [data-action="${key}"]:not(:disabled)`,
      )
      if (button) {
        e.preventDefault()
        button.click()
      }
    }
    document.addEventListener('keydown', on)
    return () => document.removeEventListener('keydown', on)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, selected, params])

  const countOf = (c: Chip): string => {
    if (c === 'mine' && counts.data) return formatNumber(counts.data.mine, lang)
    if (c === 'overdue' && counts.data) return formatNumber(counts.data.overdue, lang)
    if (c === 'unclaimed' && counts.data) return formatNumber(counts.data.unclaimed, lang)
    if (c === chip) return formatNumber(chip === 'today' ? rows.length : total, lang)
    return ''
  }
  const showList = !narrow || !selected
  const showDetail = !narrow || !!selected
  return (
    <div className="grid gap-3" data-slot="poth-inbox">
      <PageHeader title={t('inbox.title')} subtitle={t('inbox.subtitle')} />
      <div className={cn('grid gap-4', !narrow && 'grid-cols-[380px_minmax(0,1fr)] items-start')}>
        {showList ? (
          <section
            aria-label={t('poth.list')}
            data-slot="inbox-list"
            className="grid content-start gap-2 rounded-[var(--radius)] border border-line bg-surface p-3"
          >
            <div role="group" aria-label={t('inbox.title')} className="flex flex-wrap gap-1.5">
              {available.map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-pressed={chip === c}
                  onClick={() => change({ view: c === 'mine' ? '' : c, selected: '', page: '' })}
                  className={cn(
                    'min-h-11 rounded-full border px-3 text-[0.85rem]',
                    chip === c ? 'border-ink bg-ink text-surface' : 'border-line bg-surface',
                  )}
                >
                  {t(`poth.chip.${c}`)}
                  {countOf(c) ? ` ${countOf(c)}` : ''}
                </button>
              ))}
            </div>
            <input
              type="search"
              aria-label={t('inbox.filter.q')}
              placeholder={t('inbox.filter.q')}
              defaultValue={q}
              key={q}
              onKeyDown={(e) => {
                if (e.key === 'Enter')
                  change({ q: e.currentTarget.value.trim(), page: '', selected: '' })
              }}
              className="min-h-11 rounded-[var(--radius)] border border-line-strong bg-surface px-3"
            />
            {type || step ? (
              <p className="m-0 flex flex-wrap items-center gap-2 text-[0.82rem] text-muted">
                {type ? (
                  <span className="rounded-full bg-soft px-2">{ta(`type.${type}`)}</span>
                ) : null}
                {step ? (
                  <span className="rounded-full bg-soft px-2">
                    {t('poth.stepChip', { n: formatNumber(Number(step), lang) })}
                  </span>
                ) : null}
                <button
                  type="button"
                  className="min-h-11 border-0 bg-transparent underline"
                  onClick={() => change({ type: '', step: '', selected: '', page: '' })}
                >
                  {t('poth.clear')}
                </button>
              </p>
            ) : null}
            {tasks.isLoading ? <LoadingState /> : null}
            {tasks.isError ? (
              <ErrorState message={apiError(tasks.error)} onRetry={() => void tasks.refetch()} />
            ) : null}
            {tasks.data && rows.length === 0 ? (
              <EmptyState title={t(`inbox.empty.${VIEW[chip]}`)} />
            ) : null}
            <ul className="m-0 grid list-none gap-0 p-0" role="listbox" aria-label={t('poth.list')}>
              {rows.map((r) => (
                <TaskItem key={r.id} task={r} on={r.id === selected} onPick={() => select(r.id)} />
              ))}
            </ul>
            {total > 25 ? (
              <div className="flex items-center justify-between gap-2 text-sm">
                <Button
                  variant="outline"
                  className="min-h-11"
                  disabled={page <= 1}
                  onClick={() => change({ page: String(page - 1), selected: '' })}
                >
                  {t('inbox.prev')}
                </Button>
                <span>{formatNumber(page, lang)}</span>
                <Button
                  variant="outline"
                  className="min-h-11"
                  disabled={page * 25 >= total}
                  onClick={() => change({ page: String(page + 1), selected: '' })}
                >
                  {t('inbox.next')}
                </Button>
              </div>
            ) : null}
          </section>
        ) : null}
        {showDetail ? (
          <div
            data-slot="inbox-detail"
            className="min-w-0 rounded-[var(--radius)] border border-line bg-surface p-4"
          >
            {selected ? (
              <TaskPane
                key={selected}
                taskId={selected}
                onBack={narrow ? () => change({ selected: '' }) : undefined}
              />
            ) : (
              <EmptyState title={t('poth.pick')} />
            )}
          </div>
        ) : null}
      </div>
    </div>
  )
}

function TaskItem({ task, on, onPick }: { task: ApprovalTask; on: boolean; onPick: () => void }) {
  const { t } = useTranslation('approvals')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const age = ageDays(task.created_at)
  const late = task.sla_state === 'RED'
  return (
    <li role="presentation" className="border-b border-line last:border-b-0">
      {/* the button is the option: an option may hold nothing focusable (B-038) */}
      <button
        type="button"
        role="option"
        aria-selected={on}
        onClick={onPick}
        data-task={task.id}
        className={cn(
          'grid min-h-11 w-full gap-0.5 border-0 border-l-[3px] border-transparent bg-transparent px-2 py-2 text-start text-ink hover:bg-soft',
          on && 'border-l-ink bg-soft',
        )}
      >
        <span className="flex items-baseline justify-between gap-2">
          <b className="truncate text-[0.95rem]">
            {pickLang(task.application as unknown as Record<string, unknown>, 'owner_name', lang)}
          </b>
          <span
            className={cn(
              'shrink-0 rounded-full px-2 text-[0.75rem] font-semibold',
              late ? 'bg-accent text-accent-foreground' : 'bg-soft text-muted',
            )}
          >
            {t('poth.age', { count: age, n: formatNumber(age, lang) })}
          </span>
        </span>
        <small className="flex flex-wrap items-center gap-x-2 text-muted">
          <span style={{ fontFamily: 'var(--font-num)' }}>{task.application.application_no}</span>
          {task.application.op_zone_code ? (
            <span className="inline-flex items-center gap-1">
              <i
                aria-hidden
                className="size-2.5 rounded-full border border-line"
                style={{ backgroundColor: task.application.colour_hex ?? 'transparent' }}
              />
              {formatZone(task.application.op_zone_code, lang)}
            </span>
          ) : null}
          <span className="rounded-[2px] bg-soft px-1.5">
            {ta(`type.${task.application.type}`)}
          </span>
        </small>
        <small className="text-muted">
          {formatNumber(task.step.step_no, lang)}.{' '}
          {pickLang(task.step as unknown as Record<string, unknown>, 'name', lang)}
        </small>
      </button>
    </li>
  )
}

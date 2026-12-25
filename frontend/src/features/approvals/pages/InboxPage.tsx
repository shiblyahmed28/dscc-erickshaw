import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useFirstView } from '../useFirstView'
import { Link } from 'react-router'
import { useAccess } from '@/shared/auth/useAccess'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatNumber, pickLang, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useUiStyle } from '@/shared/style/context'
import { PothInbox } from '@/features/poth/PothInbox'
import { EMPTY_TASK_FILTERS, useTaskCounts, useTasks, type TaskFilters } from '../api/approvalApi'
import { SlaChip } from '../components/SlaChip'
import { WaitingToIssue } from '../components/WaitingToIssue'
import type { TaskView } from '../types'

const TYPES = [
  'NEW',
  'REGULARISE',
  'TRANSFER',
  'DUPLICATE_PLATE',
  'DUPLICATE_BLUE_BOOK',
  'CANCEL',
  // W6.3 and W8.1: the yearly fitness and the changes after registration
  'FITNESS_RENEWAL',
  'OWNER_CHANGE',
  'VEHICLE_CHANGE',
  'DRIVER_CHANGE',
  // X6.3: the driver card is retired for new work (ADR-X54); the old applications stay readable
  // but the type is not offered any more
  // X3.2: licence applications
  'MANUFACTURER_LICENCE',
  'MODEL_APPROVAL',
  'DRIVING_LICENCE',
  'GARAGE_LICENCE',
  'LICENCE_RENEWAL',
]

/** `/approvals`: my tasks, tasks I could take, and (with `approval.view_all`) every task. */
function ClassicInbox() {
  const { t } = useTranslation('approvals')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const [picked, setView] = useState<TaskView | null>(null)
  const [draft, setDraft] = useState<TaskFilters>(EMPTY_TASK_FILTERS)
  const [filters, setFilters] = useState<TaskFilters>(EMPTY_TASK_FILTERS)
  const [page, setPage] = useState(1)
  const counts = useTaskCounts()
  const first = useFirstView(counts.data)
  const view = picked ?? first
  const tasks = useTasks(view, filters, page)
  const tabs: TaskView[] = access.has('approval.view_all')
    ? ['mine', 'unclaimed', 'all']
    : ['mine', 'unclaimed']
  const n = (v: number) => formatNumber(v, lang)
  const rows = tasks.data?.results ?? []
  const total = tasks.data?.count ?? 0

  return (
    <div className="grid gap-4">
      <PageHeader title={t('inbox.title')} subtitle={t('inbox.subtitle')} />
      <div role="tablist" aria-label={t('inbox.title')} className="flex flex-wrap gap-2">
        {tabs.map((v) => (
          <button
            key={v}
            role="tab"
            aria-selected={view === v}
            onClick={() => {
              setView(v)
              setPage(1)
            }}
            className={`min-h-11 rounded-full border px-4 text-sm ${view === v ? 'border-brand bg-brand text-white' : 'border-line bg-surface'}`}
          >
            {t(`inbox.tab.${v}`)}
            {v !== 'all' && counts.data ? ` (${n(counts.data[v])})` : ''}
          </button>
        ))}
      </div>

      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          setFilters(draft)
          setPage(1)
        }}
      >
        <label className="grid gap-1 text-sm">
          {t('inbox.filter.q')}
          <Input
            value={draft.q}
            onChange={(e) => setDraft({ ...draft, q: e.target.value })}
            className="h-11"
          />
        </label>
        <label className="grid gap-1 text-sm">
          {t('inbox.filter.sla')}
          <select
            className="min-h-11 rounded-md border border-line bg-surface px-2"
            value={draft.sla}
            onChange={(e) => setDraft({ ...draft, sla: e.target.value as TaskFilters['sla'] })}
          >
            <option value="">{t('inbox.filter.any')}</option>
            {(['GREEN', 'AMBER', 'RED'] as const).map((s) => (
              <option key={s} value={s}>
                {t(`sla.${s}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm">
          {t('inbox.filter.type')}
          <select
            className="min-h-11 rounded-md border border-line bg-surface px-2"
            value={draft.type}
            onChange={(e) => setDraft({ ...draft, type: e.target.value })}
          >
            <option value="">{t('inbox.filter.any')}</option>
            {TYPES.map((k) => (
              <option key={k} value={k}>
                {ta(`type.${k}`)}
              </option>
            ))}
          </select>
        </label>
        <Button type="submit" className="min-h-11">
          {t('inbox.filter.apply')}
        </Button>
      </form>

      {tasks.isLoading ? (
        <LoadingState />
      ) : tasks.isError ? (
        <ErrorState message={apiError(tasks.error)} onRetry={() => void tasks.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={t(`inbox.empty.${view}`)} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t(`inbox.tab.${view}`)}>
          {rows.map((r) => (
            <li
              key={r.id}
              className="relative grid gap-1 rounded-xl border border-line bg-surface p-3 hover:bg-soft sm:grid-cols-[1fr_auto]"
            >
              <div className="grid gap-0.5">
                {/* the link covers the whole card, so a click anywhere on it opens the task */}
                <Link
                  to={`/approvals/${r.id}`}
                  className="min-h-6 font-semibold after:absolute after:inset-0 after:rounded-xl"
                >
                  {r.application.application_no}
                </Link>
                <span className="text-sm">
                  {ta(`type.${r.application.type}`)} ·{' '}
                  {pickLang(
                    r.application as unknown as Record<string, unknown>,
                    'owner_name',
                    lang,
                  ) || '—'}
                  {r.application.op_zone_code
                    ? ` · ${formatZone(r.application.op_zone_code, lang)}`
                    : ''}
                </span>
                <span className="text-xs text-muted">
                  {n(r.step.step_no)}.{' '}
                  {pickLang(r.step as unknown as Record<string, unknown>, 'name', lang)} ·{' '}
                  {pickLang(r.step as unknown as Record<string, unknown>, 'role_name', lang)}
                  {r.claimed_by
                    ? ` · ${t('inbox.claimedBy', { name: pickLang(r.claimed_by as unknown as Record<string, unknown>, 'name', lang) })}`
                    : ''}
                </span>
              </div>
              <div className="grid content-start justify-items-end gap-1">
                <SlaChip state={r.sla_state} dueOn={r.due_on} paused={r.paused} />
              </div>
            </li>
          ))}
        </ul>
      )}
      {total > 25 ? (
        <div className="flex items-center gap-2">
          <Button variant="outline" disabled={page === 1} onClick={() => setPage(page - 1)}>
            {t('inbox.prev')}
          </Button>
          <span className="text-sm">{n(page)}</span>
          <Button variant="outline" disabled={page * 25 >= total} onClick={() => setPage(page + 1)}>
            {t('inbox.next')}
          </Button>
        </div>
      ) : null}
    </div>
  )
}

/** `/approvals`: the classic list, or the Path split inbox (X12.5). */
export default function InboxPage() {
  const { style } = useUiStyle()
  return (
    <div className="grid gap-4">
      <WaitingToIssue />
      {style === 'poth' ? <PothInbox /> : <ClassicInbox />}
    </div>
  )
}

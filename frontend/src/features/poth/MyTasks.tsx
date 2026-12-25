import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useTasks } from '@/features/approvals/api/approvalApi'
import type { ApprovalTask } from '@/features/approvals/types'
import { EmptyState } from '@/shared/components/EmptyState'
import { formatNumber, pickLang, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { ageDays, initials } from './lib'

/** One line of a task list: avatar, name, number, zone, service tag and an age chip (red when late). */
export function TaskLine({ task, to }: { task: ApprovalTask; to: string }) {
  const { t } = useTranslation('dashboard')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const name = pickLang(task.application as unknown as Record<string, unknown>, 'owner_name', lang)
  const age = ageDays(task.created_at)
  const late = task.sla_state === 'RED'
  return (
    <li className="border-b border-line last:border-b-0">
      <Link
        to={to}
        className="grid min-h-11 grid-cols-[2.25rem_1fr_auto] items-center gap-3 py-2 text-ink no-underline hover:bg-soft"
      >
        <span
          aria-hidden
          className="grid size-9 place-items-center rounded-full bg-ink text-[0.8rem] font-bold text-surface"
        >
          {initials(name)}
        </span>
        <span className="grid min-w-0 gap-0.5">
          <b className="truncate text-[0.95rem]">{name}</b>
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
        </span>
        <span
          data-slot="age"
          className={cn(
            'rounded-full px-2 py-0.5 text-[0.78rem] font-semibold',
            late ? 'bg-accent text-accent-foreground' : 'bg-soft text-muted',
          )}
        >
          {t('poth.tasks.age', { count: age, n: formatNumber(age, lang) })}
        </span>
      </Link>
    </li>
  )
}

/** "আপনার কাজ": the top five of my inbox, each opening in the split inbox. */
export function MyTasks() {
  const { t } = useTranslation('dashboard')
  const q = useTasks('mine', { sla: '', type: '', q: '' }, 1)
  const rows = (q.data?.results ?? []).slice(0, 5)
  return (
    <section
      aria-label={t('poth.tasks.title')}
      data-slot="my-tasks"
      className="grid content-start gap-2 rounded-[var(--radius)] border border-line bg-surface p-4"
    >
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="m-0 text-[1.05rem] font-semibold">{t('poth.tasks.title')}</h3>
        <Link to="/approvals" className="min-h-11 content-center text-sm">
          {t('inbox.all')}
        </Link>
      </div>
      {rows.length === 0 ? (
        <EmptyState title={t('nothi.desk.empty')} />
      ) : (
        <ul className="m-0 grid list-none p-0">
          {rows.map((r) => (
            <TaskLine key={r.id} task={r} to={`/approvals?selected=${r.id}`} />
          ))}
        </ul>
      )}
    </section>
  )
}

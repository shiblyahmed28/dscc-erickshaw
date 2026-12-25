import { useTranslation } from 'react-i18next'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { formatDate, pickLang, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useWorkflowProgress } from '../api/approvalApi'

const STEP_VARIANT: Record<string, ChipVariant> = {
  DONE: 'good',
  ACTIVE: 'warning',
  PENDING: 'neutral',
  CANCELLED: 'neutral',
}

/** The chain of steps with who decided each task and when (the left rail of the review screen). */
export function WorkflowProgress({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  const q = useWorkflowProgress(applicationId)
  if (q.isLoading) return <LoadingState />
  const steps = q.data?.steps ?? []
  if (steps.length === 0) return <p className="m-0 text-sm text-muted">{t('progress.none')}</p>
  return (
    <ol className="m-0 grid list-none gap-3 p-0" aria-label={t('progress.title')}>
      {steps.map((s) => (
        <li
          key={`${s.step_no}-${s.role_code}`}
          className="grid gap-1 rounded-lg border border-line p-2"
        >
          <div className="flex flex-wrap items-center gap-2">
            <strong>
              {formatNumber(s.step_no, lang)}.{' '}
              {pickLang(s as unknown as Record<string, unknown>, 'name', lang)}
            </strong>
            <StatusChip variant={STEP_VARIANT[s.status] ?? 'neutral'}>
              {t(`progress.status.${s.status}`)}
            </StatusChip>
          </div>
          {/* a step nobody decides (a fee, a booking) has no role */}
          {s.role_code ? (
            <span className="text-xs text-muted">
              {pickLang(s as unknown as Record<string, unknown>, 'role_name', lang)} ·{' '}
              {t(`progress.mode.${s.mode}`)}
            </span>
          ) : null}
          <ul className="m-0 list-none p-0 text-sm">
            {s.tasks.map((task) => (
              <li key={task.id}>
                {t(`progress.task.${task.status}`)}
                {task.decided_by
                  ? ` · ${pickLang(task.decided_by as unknown as Record<string, unknown>, 'name', lang)}`
                  : task.assignee
                    ? ` · ${pickLang(task.assignee as unknown as Record<string, unknown>, 'name', lang)}`
                    : ''}
                {task.decided_at ? ` · ${formatDate(task.decided_at, lang)}` : ''}
                {task.comment ? ` — ${task.comment}` : ''}
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ol>
  )
}

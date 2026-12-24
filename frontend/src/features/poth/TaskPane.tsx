import { useTranslation } from 'react-i18next'
import { QuestionsPanel } from '@/features/approvals/components/QuestionsPanel'
import { Link } from 'react-router'
import { useApplication } from '@/features/applications/api/applicationApi'
import { ChassisReviewBanner } from '@/features/applications/components/ChassisReviewBanner'
import { ServiceRequestPanel } from '@/features/applications/components/ServiceRequestPanel'
import { FitnessPanel } from '@/features/fitness/components/FitnessPanel'
import { RegistrationAreaPanel } from '@/features/applications/components/RegistrationAreaPanel'
import { ApplicationSections } from '@/features/applications/pages/ApplicationDetailPage'
import { LICENCE_TYPES } from '@/features/licenceApps/types'
import { useStaffTracker, useTask, useWorkflowProgress } from '@/features/approvals/api/approvalApi'
import { DecisionPanel } from '@/features/approvals/components/DecisionPanel'
import { HandoverPanel } from '@/features/approvals/components/HandoverPanel'
import {
  ApplicantChecks,
  Documents,
  HistoryPanel,
} from '@/features/approvals/components/ReviewPanels'
import { SlaChip } from '@/features/approvals/components/SlaChip'
import type { ProgressStep } from '@/features/approvals/types'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'

/** The steps of this application as small stations: done, the one it is at (yellow) and to come. */
export function MiniTransit({ steps }: { steps: ProgressStep[] }) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  if (steps.length === 0) return null
  return (
    // it scrolls sideways when the steps do not fit: the keyboard must be able to reach it
    <ol
      // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
      tabIndex={0}
      aria-label={t('poth.steps')}
      data-slot="mini-transit"
      className="m-0 flex list-none gap-0 overflow-x-auto p-0"
    >
      {steps.map((s) => (
        <li key={s.step_no} className="relative min-w-20 flex-1 text-center">
          <span aria-hidden className="absolute inset-x-0 top-[0.55rem] h-0.5 bg-line-strong" />
          <span
            aria-hidden
            className={cn(
              'relative z-10 mx-auto block size-3 rounded-full border-[3px] border-ink',
              s.status === 'DONE' ? 'bg-ink' : 'bg-surface',
              s.status === 'ACTIVE' && 'border-[var(--signal-ink)] bg-[var(--signal)]',
            )}
          />
          <small
            className={cn(
              'mt-1 block text-[0.72rem] text-muted',
              s.status === 'ACTIVE' && 'font-bold text-ink',
            )}
          >
            {pickLang(s as unknown as Record<string, unknown>, 'name', lang)}
          </small>
        </li>
      ))}
    </ol>
  )
}

/** The right half of the split inbox: the selected task as the review page shows it, with the
 * decision panel in a bar that stays in view. The moves are the ones the API allows. */
export function TaskPane({ taskId, onBack }: { taskId: string; onBack?: () => void }) {
  const { t } = useTranslation('approvals')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const task = useTask(taskId)
  const appId = task.data?.application.id
  const app = useApplication(appId)
  const tracker = useStaffTracker(appId)
  const progress = useWorkflowProgress(appId)
  if (task.isLoading) return <LoadingState />
  if (task.isError || !task.data)
    return task.isError ? (
      <ErrorState message={apiError(task.error)} onRetry={() => void task.refetch()} />
    ) : (
      <EmptyState title={t('review.notFound')} />
    )
  const d = task.data
  const a = app.data
  const licence = LICENCE_TYPES.includes(d.application.type)
  const flags = d.application.flags
  return (
    <article data-slot="task-pane" aria-label={d.application.application_no} className="grid gap-4">
      {onBack ? (
        <Button variant="outline" className="min-h-11 w-fit" onClick={onBack}>
          {t('poth.back')}
        </Button>
      ) : null}
      <header className="grid gap-1.5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="m-0 text-[1.4rem]" style={{ fontFamily: 'var(--font-num)' }}>
            {d.application.application_no}
          </h2>
          <Link to={`/approvals/${d.id}`} className="min-h-11 content-center text-sm">
            {t('poth.openFull')}
          </Link>
        </div>
        <p className="m-0 text-[0.9rem] text-muted">
          {pickLang(d.application as unknown as Record<string, unknown>, 'owner_name', lang)} ·{' '}
          {ta(`type.${d.application.type}`)}
          {a?.submitted_at
            ? ` · ${t('poth.submitted', { when: formatDateTime(a.submitted_at, lang) })}`
            : ''}
          {` · ${t(`poth.channel.${d.application.channel}`, { defaultValue: d.application.channel })}`}
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <SlaChip state={d.sla_state} dueOn={d.due_on} paused={d.paused} />
          <StatusChip variant="neutral">{ta(`state.${d.application.state}`)}</StatusChip>
          {flags.map((f) => (
            <StatusChip key={f} variant={f === 'OVER_NID_LIMIT' ? 'critical' : 'warning'}>
              {ta(`flag.${f}`, { defaultValue: f })}
            </StatusChip>
          ))}
        </div>
      </header>
      <ChassisReviewBanner review={d.chassis_review} />
      <MiniTransit steps={progress.data?.steps ?? []} />
      {licence ? (
        <p className="m-0 rounded-[var(--radius)] border border-line bg-soft p-3 text-sm">
          {t('poth.licenceNote')}{' '}
          <Link to={`/licence-applications/${d.application.id}`}>{t('poth.openFull')}</Link>
        </p>
      ) : !a ? (
        <LoadingState />
      ) : (
        <>
          {a.service_request ? <ServiceRequestPanel rows={a.service_request.rows} /> : null}
          {d.fitness &&
          d.step.gates.some((g) => g.startsWith('INSPECTION') || g.startsWith('FITNESS')) ? (
            <section className="grid gap-2">
              <h3 className="m-0 text-base font-semibold">{t('review.fitness')}</h3>
              <FitnessPanel task={d} />
            </section>
          ) : null}
          <QuestionsPanel applicationId={a.id} />
          <div className="grid gap-4 xl:grid-cols-2" data-slot="task-panels">
            <RegistrationAreaPanel app={a} />
            <ApplicationSections app={a} documents={<></>} requestShownAbove />
          </div>
          <Documents app={a} canVerify={Boolean(d.can_verify) && d.status === 'PENDING'} />
          <ApplicantChecks app={a} task={d} />
          {tracker.data && tracker.data.history.length > 0 ? (
            <section className="grid gap-2">
              <h3 className="m-0 text-base font-semibold">{t('history.title')}</h3>
              <HistoryPanel history={tracker.data.history} />
            </section>
          ) : null}
        </>
      )}
      {!licence ? (
        <div
          data-slot="action-bar"
          className="sticky bottom-0 z-10 -mx-4 border-t-2 border-ink bg-surface p-3 shadow-[0_-6px_12px_-8px_rgb(0_0_0/0.25)]"
        >
          {d.step.gates.includes('HANDED_OVER') ? (
            a?.registration_id ? (
              <HandoverPanel registrationId={a.registration_id} />
            ) : (
              <LoadingState />
            )
          ) : (
            <DecisionPanel task={d} />
          )}
          <p className="m-0 mt-1.5 text-[0.75rem] text-muted">{t('poth.keys')}</p>
        </div>
      ) : null}
    </article>
  )
}

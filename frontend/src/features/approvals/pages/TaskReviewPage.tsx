import { useTranslation } from 'react-i18next'
import { LICENCE_TYPES } from '@/features/licenceApps/types'
import { Link, Navigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { ApplicationPaymentsPanel } from '@/features/finance/components/ApplicationPaymentsPanel'
import { Can } from '@/shared/auth/Can'
import { ApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { RegistrationAreaPanel } from '@/features/applications/components/RegistrationAreaPanel'
import { useApplication } from '@/features/applications/api/applicationApi'
import { ChassisReviewBanner } from '@/features/applications/components/ChassisReviewBanner'
import { ServiceRequestPanel } from '@/features/applications/components/ServiceRequestPanel'
import { ApplicationSections, Section } from '@/features/applications/pages/ApplicationDetailPage'
import type { ApplicationDetail } from '@/features/applications/types'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  useStaffTracker,
  useTask,
  useVerifyApplicant,
  useVerifyDocument,
  useWorkflowProgress,
} from '../api/approvalApi'
import { DecisionBox, FileFolder, FileHead, NoteSheet, type Note } from '@/features/nothi/FileView'
import { stepOf } from '@/features/nothi/stepOf'
import { useAccess } from '@/shared/auth/useAccess'
import { useUiStyle } from '@/shared/style/context'
import { formatDate } from '@/shared/i18n/format'
import { HandoverPanel } from '../components/HandoverPanel'
import {
  ChecksPanel,
  ClockPanel,
  WaitingPanel,
  GarageChange,
  HistoryPanel,
} from '../components/ReviewPanels'
import { FitnessPanel } from '@/features/fitness/components/FitnessPanel'
import { NidCheckPanel } from '@/features/person/nidCheck/NidCheckPanel'
import { DecisionPanel } from '../components/DecisionPanel'
import { DocumentList } from '@/features/applications/components/DocumentList'
import { SlaChip } from '../components/SlaChip'
import { WorkflowProgress } from '../components/WorkflowProgress'
import type { ApprovalTaskDetail } from '../types'

function Documents({ app, canVerify }: { app: ApplicationDetail; canVerify: boolean }) {
  const { t } = useTranslation('approvals')
  const { t: ta } = useTranslation('applications')
  const apiError = useApiError()
  const verify = useVerifyDocument(app.id)
  const set = (docId: string, status: 'VERIFIED' | 'REJECTED') =>
    verify.mutateAsync({ docId, status }).catch((e: unknown) => toast.error(apiError(e)))
  return (
    <Section title={ta('detail.documents')}>
      {app.documents.length === 0 ? (
        <span className="text-muted">{ta('detail.noDocs')}</span>
      ) : (
        <DocumentList
          documents={app.documents}
          extra={(d) => (
            <>
              <StatusChip
                variant={
                  d.status === 'VERIFIED'
                    ? 'good'
                    : d.status === 'REJECTED'
                      ? 'critical'
                      : 'neutral'
                }
              >
                {t(`docs.${d.status}`)}
              </StatusChip>
              {canVerify && d.file ? (
                <span className="ms-auto flex gap-1">
                  <Button
                    size="sm"
                    variant="outline"
                    className="min-h-11"
                    onClick={() => void set(d.id, 'VERIFIED')}
                  >
                    {t('docs.verify')}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="min-h-11"
                    onClick={() => void set(d.id, 'REJECTED')}
                  >
                    {t('docs.reject')}
                  </Button>
                </span>
              ) : null}
            </>
          )}
        />
      )}
    </Section>
  )
}

function ApplicantChecks({ app, task }: { app: ApplicationDetail; task: ApprovalTaskDetail }) {
  const { t } = useTranslation('approvals')
  const apiError = useApiError()
  const nid = useVerifyApplicant(app.id, 'verify-nid')
  const link = useVerifyApplicant(app.id, 'verify-link')
  const run = (m: typeof nid, done: string) =>
    m
      .mutateAsync()
      .then(() => toast.success(done))
      .catch((e: unknown) => toast.error(apiError(e)))
  if (!task.can_verify) return null
  return (
    <Section title={t('checks.title')}>
      <div className="flex flex-wrap gap-2">
        <Can perm="person.verify_nid">
          <Button
            variant="outline"
            className="min-h-11"
            disabled={nid.isPending}
            onClick={() => void run(nid, t('checks.nidDone'))}
          >
            {t('checks.nid')}
          </Button>
        </Can>
        {app.channel === 'ONLINE' ? (
          <Button
            variant="outline"
            className="min-h-11"
            disabled={link.isPending}
            onClick={() => void run(link, t('checks.linkDone'))}
          >
            {t('checks.link')}
          </Button>
        ) : null}
      </div>
      {app.applicant_person_id ? (
        <NidCheckPanel
          path={`/workflow/applications/${app.id}/nid-check/`}
          last={app.nid_check ?? null}
        />
      ) : null}
    </Section>
  )
}

/** `/approvals/:id`: the application on the left, the chain and the decision panel on the right. */
export default function TaskReviewPage() {
  const { t } = useTranslation('approvals')
  const { t: ta } = useTranslation('applications')
  const { t: tp } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const { id } = useParams()
  const task = useTask(id)
  const app = useApplication(task.data?.application.id)
  const tracker = useStaffTracker(task.data?.application.id)
  const progress = useWorkflowProgress(task.data?.application.id)
  const { style } = useUiStyle()
  const access = useAccess()
  if (task.isLoading) return <LoadingState />
  // a decided task is no longer open to somebody without "view all": the refetch after their own
  // decision answers 404, which is not an error to them
  if (task.error instanceof ApiError && task.error.status === 404)
    return (
      <div className="grid justify-items-center gap-3">
        <EmptyState title={t('review.closed')} />
        <Link to="/approvals" className="inline-flex min-h-11 content-center underline">
          {t('review.back')}
        </Link>
      </div>
    )
  if (task.isError || !task.data)
    return (
      <ErrorState
        message={task.isError ? apiError(task.error) : t('review.notFound')}
        onRetry={() => void task.refetch()}
      />
    )
  const d = task.data
  if (LICENCE_TYPES.includes(d.application.type))
    // X3.2: a licence application has its own generic review page
    return <Navigate to={`/licence-applications/${d.application.id}`} replace />
  const flags = d.application.flags
  if (style === 'nothi') {
    // the nothi file view (X12.4): the same panels and the same decision panel, set as a file
    const steps = progress.data?.steps ?? []
    const notes: Note[] = steps.flatMap((s) =>
      s.tasks
        .filter((x) => x.decided_at)
        .map((x) => ({
          id: x.id,
          who: x.decided_by
            ? pickLang(x.decided_by as unknown as Record<string, unknown>, 'name', lang)
            : pickLang(s as unknown as Record<string, unknown>, 'role_name', lang),
          when: formatDate(x.decided_at ?? '', lang),
          text: [
            `${s.step_no}. ${pickLang(s as unknown as Record<string, unknown>, 'name', lang)}: ${t(`progress.task.${x.status}`)}`,
            x.comment,
          ]
            .filter(Boolean)
            .join(' — '),
        })),
    )
    notes.push({
      id: 'open',
      who: pickLang(d.step as unknown as Record<string, unknown>, 'role_name', lang),
      when: d.due_on ? formatDate(d.due_on, lang) : '',
      text: `${d.step.step_no}. ${pickLang(d.step as unknown as Record<string, unknown>, 'name', lang)}`,
      current: true,
    })
    for (const s of steps.filter((x) => x.status === 'PENDING' && x.step_no > d.step.step_no))
      notes.push({
        id: `next-${s.step_no}`,
        who: pickLang(s as unknown as Record<string, unknown>, 'role_name', lang),
        when: '',
        text: `${s.step_no}. ${pickLang(s as unknown as Record<string, unknown>, 'name', lang)}`,
        upcoming: true,
      })
    const a = app.data
    const showFitness =
      d.fitness && d.step.gates.some((g) => g.startsWith('INSPECTION') || g.startsWith('FITNESS'))
    return (
      <div className="grid gap-4">
        <FileHead
          fileNo={d.application.application_no}
          line={ta(`type.${d.application.type}`)}
          stamp={stepOf(steps)}
          meta={[
            { label: ta('detail.state'), value: ta(`state.${d.application.state}`) },
            { label: ta('detail.zone'), value: d.application.op_zone_code ?? '—' },
            {
              label: ta('detail.sla'),
              value: <SlaChip state={d.sla_state} dueOn={d.due_on} paused={d.paused} />,
            },
          ]}
          actions={
            <>
              <Button asChild variant="outline">
                <Link to="/approvals">{t('review.back')}</Link>
              </Button>
              <Button asChild variant="outline">
                <Link to={`/applications/${d.application.id}`}>{t('review.full')}</Link>
              </Button>
            </>
          }
        />
        {flags.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {flags.includes('OVER_NID_LIMIT') ? (
              <StatusChip variant="critical">{ta('flag.OVER_NID_LIMIT')}</StatusChip>
            ) : null}
            {flags.includes('HUB_UNAVAILABLE') ? (
              <StatusChip variant="warning">{ta('flag.HUB_UNAVAILABLE')}</StatusChip>
            ) : null}
          </div>
        ) : null}
        <ChassisReviewBanner review={d.chassis_review} />
        <FileFolder
          // the step that needs an inspection opens on it
          initial={showFitness ? 'fitness' : 'file'}
          tabs={[
            {
              id: 'file',
              label: t('nothi.tabs.file'),
              content: !a ? (
                <LoadingState />
              ) : (
                <>
                  {a.service_request ? <ServiceRequestPanel rows={a.service_request.rows} /> : null}
                  <RegistrationAreaPanel app={a} />
                  <ApplicationSections app={a} documents={<></>} requestShownAbove />
                </>
              ),
            },
            {
              id: 'documents',
              label: t('nothi.tabs.documents'),
              hidden: !a || a.documents.length === 0,
              content: a ? (
                <Documents app={a} canVerify={Boolean(d.can_verify) && d.status === 'PENDING'} />
              ) : null,
            },
            {
              id: 'checks',
              label: t('nothi.tabs.checks'),
              hidden: !a,
              content: a ? (
                <>
                  <ApplicantChecks app={a} task={d} />
                  {tracker.data ? (
                    <>
                      <Section title={t('waiting.title')}>
                        <WaitingPanel tracker={tracker.data} />
                      </Section>
                      <Section title={t('clock.title')}>
                        <ClockPanel clock={tracker.data.clock} />
                      </Section>
                      <Section title={t('autochecks.title')}>
                        <ChecksPanel
                          applicationId={d.application.id}
                          checks={tracker.data.checks ?? []}
                          canRerun={Boolean(d.can_verify) && d.status === 'PENDING'}
                        />
                      </Section>
                      {d.can_verify && d.application.state === 'UNDER_DSCC_VERIFICATION' ? (
                        <Can perm="application.change_garage">
                          <Section title={t('garage.title')}>
                            <GarageChange applicationId={d.application.id} />
                          </Section>
                        </Can>
                      ) : null}
                    </>
                  ) : null}
                </>
              ) : null,
            },
            {
              id: 'fitness',
              label: t('nothi.tabs.fitness'),
              hidden: !showFitness,
              content: d.fitness ? <FitnessPanel task={d} /> : null,
            },
            {
              id: 'payments',
              label: t('nothi.tabs.payments'),
              hidden: !access.has('page.revenue'),
              content: <ApplicationPaymentsPanel applicationId={d.application.id} />,
            },
            {
              id: 'progress',
              label: t('nothi.tabs.progress'),
              content: <WorkflowProgress applicationId={d.application.id} />,
            },
            {
              id: 'history',
              label: t('nothi.tabs.history'),
              hidden: !tracker.data || tracker.data.history.length === 0,
              content: tracker.data ? <HistoryPanel history={tracker.data.history} /> : null,
            },
          ]}
          side={
            <>
              <NoteSheet title={t('nothi.noteSheet')} notes={notes} />
              <DecisionBox title={t('review.decision')}>
                {d.step.gates.includes('HANDED_OVER') ? (
                  a?.registration_id ? (
                    <HandoverPanel registrationId={a.registration_id} />
                  ) : (
                    <LoadingState />
                  )
                ) : (
                  <DecisionPanel task={d} />
                )}
              </DecisionBox>
              {d.escalations.length > 0 ? (
                <Section title={t('review.escalations')}>
                  <ul className="m-0 grid list-none gap-1 p-0">
                    {d.escalations.map((e) => (
                      <li key={e.id}>
                        {pickLang(e.from_user as unknown as Record<string, unknown>, 'name', lang)}{' '}
                        → {pickLang(e.to_user as unknown as Record<string, unknown>, 'name', lang)}{' '}
                        — {e.reason}
                      </li>
                    ))}
                  </ul>
                </Section>
              ) : null}
            </>
          }
        />
      </div>
    )
  }
  return (
    <div className="grid gap-4">
      <PageHeader
        title={d.application.application_no}
        subtitle={`${ta(`type.${d.application.type}`)} · ${d.step.step_no}. ${pickLang(d.step as unknown as Record<string, unknown>, 'name', lang)}`}
        actions={
          <>
            <Button asChild variant="outline">
              <Link to="/approvals">{t('review.back')}</Link>
            </Button>
            <Button asChild variant="outline">
              <Link to={`/applications/${d.application.id}`}>{t('review.full')}</Link>
            </Button>
          </>
        }
      />
      <div className="flex flex-wrap items-center gap-2">
        <SlaChip state={d.sla_state} dueOn={d.due_on} paused={d.paused} />
        <StatusChip variant="neutral">{ta(`state.${d.application.state}`)}</StatusChip>
        {flags.includes('OVER_NID_LIMIT') ? (
          <StatusChip variant="critical">{ta('flag.OVER_NID_LIMIT')}</StatusChip>
        ) : null}
        {flags.includes('HUB_UNAVAILABLE') ? (
          <StatusChip variant="warning">{ta('flag.HUB_UNAVAILABLE')}</StatusChip>
        ) : null}
      </div>
      <ChassisReviewBanner review={d.chassis_review} />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="grid content-start gap-4">
          {app.isLoading || !app.data ? (
            <LoadingState />
          ) : (
            <>
              {app.data.service_request ? (
                <ServiceRequestPanel rows={app.data.service_request.rows} />
              ) : null}
              <Documents
                app={app.data}
                canVerify={Boolean(d.can_verify) && d.status === 'PENDING'}
              />
              <ApplicantChecks app={app.data} task={d} />
              <RegistrationAreaPanel app={app.data} />
              <ApplicationSections app={app.data} documents={<></>} requestShownAbove />
            </>
          )}
        </div>
        <div className="grid content-start gap-4">
          {d.fitness &&
          d.step.gates.some((g) => g.startsWith('INSPECTION') || g.startsWith('FITNESS')) ? (
            <Section title={t('review.fitness')}>
              <FitnessPanel task={d} />
            </Section>
          ) : null}
          {d.step.gates.includes('HANDED_OVER') ? (
            // the collection step ends with the owner's code, never with a button
            <Section title={t('handover.title')}>
              {app.data?.registration_id ? (
                <HandoverPanel registrationId={app.data.registration_id} />
              ) : (
                <LoadingState />
              )}
            </Section>
          ) : (
            <Section title={t('review.decision')}>
              <DecisionPanel task={d} />
            </Section>
          )}
          {tracker.data ? (
            <>
              <Section title={t('waiting.title')}>
                <WaitingPanel tracker={tracker.data} />
              </Section>
              <Section title={t('clock.title')}>
                <ClockPanel clock={tracker.data.clock} />
              </Section>
              <Section title={t('autochecks.title')}>
                <ChecksPanel
                  applicationId={d.application.id}
                  checks={tracker.data.checks ?? []}
                  canRerun={Boolean(d.can_verify) && d.status === 'PENDING'}
                />
              </Section>
              {d.can_verify && d.application.state === 'UNDER_DSCC_VERIFICATION' ? (
                <Can perm="application.change_garage">
                  <Section title={t('garage.title')}>
                    <GarageChange applicationId={d.application.id} />
                  </Section>
                </Can>
              ) : null}
            </>
          ) : null}
          <Can perm="page.revenue">
            <Section title={tp('panel.title')}>
              <ApplicationPaymentsPanel applicationId={d.application.id} />
            </Section>
          </Can>
          <Section title={t('progress.title')}>
            <WorkflowProgress applicationId={d.application.id} />
          </Section>
          {tracker.data && tracker.data.history.length > 0 ? (
            <Section title={t('history.title')}>
              <HistoryPanel history={tracker.data.history} />
            </Section>
          ) : null}
          {d.escalations.length > 0 ? (
            <Section title={t('review.escalations')}>
              <ul className="m-0 grid list-none gap-1 p-0">
                {d.escalations.map((e) => (
                  <li key={e.id}>
                    {pickLang(e.from_user as unknown as Record<string, unknown>, 'name', lang)} →{' '}
                    {pickLang(e.to_user as unknown as Record<string, unknown>, 'name', lang)} —{' '}
                    {e.reason}
                  </li>
                ))}
              </ul>
            </Section>
          ) : null}
        </div>
      </div>
    </div>
  )
}

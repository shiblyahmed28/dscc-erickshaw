import { ChassisReviewBanner } from '../components/ChassisReviewBanner'
import { DocumentList } from '../components/DocumentList'
import { RegistrationAreaPanel } from '../components/RegistrationAreaPanel'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { LICENCE_TYPES } from '@/features/licenceApps/types'
import { Link, Navigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { openPdf } from '@/features/fitness/api/fitnessApi'
import { RecordLink } from '@/shared/auth/RecordLink'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatDateTime, toBnDigits, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { CollectionPanel } from '@/features/approvals/components/HandoverPanel'
import { QuestionsPanel } from '@/features/approvals/components/QuestionsPanel'
import { useWorkflowProgress } from '@/features/approvals/api/approvalApi'
import { FileFolder, FileHead, NoteSheet, type Note } from '@/features/nothi/FileView'
import { stepOf } from '@/features/nothi/stepOf'
import { useAccess } from '@/shared/auth/useAccess'
import { useUiStyle } from '@/shared/style/context'
import { useApplication, useTimeline, useWithdrawDraft } from '../api/applicationApi'
import { ServiceRequestPanel } from '../components/ServiceRequestPanel'
import { dueOn, hasForm1, ISSUED_STATES, stateLabelKey } from '../states'
import { RejectionActions } from '@/features/appeals/components/RejectionActions'
import { RegistrationPanel } from '@/features/registration/components/RegistrationPanel'
import { FlagChips } from '../components/Messages'
import { ApplicationPaymentsPanel } from '@/features/finance/components/ApplicationPaymentsPanel'
import type { ApplicationDetail } from '../types'

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section aria-label={title} className="grid gap-2 rounded-xl border border-line bg-surface p-4">
      <h3 className="m-0 text-sm font-semibold">{title}</h3>
      <div className="text-sm">{children}</div>
    </section>
  )
}

const NOTHING_TO_COLLECT = ['TRANSFER', 'CANCEL']

function CollectionSection({ app }: { app: ApplicationDetail }) {
  const { t } = useTranslation('approvals')
  if (
    !app.registration_id ||
    !ISSUED_STATES.includes(app.state) ||
    NOTHING_TO_COLLECT.includes(app.type)
  ) {
    return null
  }
  return (
    <Can perm="registration.handover">
      <Section title={t('handover.title')}>
        <CollectionPanel
          applicationId={app.id}
          registrationId={app.registration_id}
          state={app.state}
        />
      </Section>
    </Can>
  )
}

/** The Schedule I data of an application: flags, owner, vehicle, garage, drivers, documents. The
 * officer's review screen passes its own ``documents`` (with verify buttons). */
export function ApplicationSections({
  app,
  documents,
  requestShownAbove = false,
}: {
  app: ApplicationDetail
  documents?: React.ReactNode
  /** The review page shows the requested change first, above the documents. */
  requestShownAbove?: boolean
}) {
  const { t } = useTranslation('applications')
  const { t: tf } = useTranslation('fleet')
  const lang = useLang()
  const digits = (v: string | number | null | undefined) =>
    lang === 'bn' ? toBnDigits(String(v ?? '')) : String(v ?? '')
  const form = app.form_data
  const name = (s?: { name_bn: string; name_en: string }) =>
    s ? (lang === 'bn' ? s.name_bn : s.name_en || s.name_bn) : '—'
  const drivers: Array<{
    shift: string
    who: string
    person_id?: string
    summary?: { name_bn: string; name_en: string }
  }> = form.drivers?.drivers ?? []
  return (
    <>
      {app.service_request && !requestShownAbove ? (
        <ServiceRequestPanel rows={app.service_request.rows} />
      ) : null}
      <Section title={t('detail.flags')}>
        {app.flags.length > 0 ? (
          <FlagChips flags={app.flags} />
        ) : (
          <span className="text-muted">{t('detail.noFlags')}</span>
        )}
      </Section>
      {/* a request after registration carries no Form-1: whose it is, for which vehicle, and
          what it asks to change are shown */}
      {app.service_request || !hasForm1(app.type) ? (
        <>
          <Section title={t('detail.owner')}>
            {name({ name_bn: app.owner_name_bn, name_en: app.owner_name_en }) || '—'}
          </Section>
          <Section title={t('detail.vehicle')}>
            {app.vehicle_id ? (
              <RecordLink to={`/vehicles/${app.vehicle_id}`} dir="ltr">
                {app.chassis_no}
              </RecordLink>
            ) : (
              '—'
            )}
          </Section>
        </>
      ) : (
        <>
          <Section title={t('detail.owner')}>
            {name(form.owner?.summary)} ·{' '}
            <span dir="ltr">{digits(form.owner?.summary?.nid) || '—'}</span>
            {app.applicant_person_id ? (
              <>
                {' '}
                <Link to={`/persons/${app.applicant_person_id}`}>›</Link>
              </>
            ) : null}
          </Section>
          <Section title={t('detail.vehicle')}>
            {app.vehicle_id ? (
              <RecordLink to={`/vehicles/${app.vehicle_id}`} dir="ltr">
                {form.vehicle?.summary?.chassis_no ?? app.chassis_no}
              </RecordLink>
            ) : (
              <span>
                <span dir="ltr">{form.vehicle?.summary?.chassis_no ?? '—'}</span> ·{' '}
                {t(app.submitted_at ? 'detail.vehicleMissing' : 'detail.vehicleOpen')}
              </span>
            )}
            {form.vehicle?.condition_notes ? (
              <p className="m-0 mt-1 text-muted">{form.vehicle.condition_notes}</p>
            ) : null}
          </Section>
          <Section title={t('detail.garage')}>
            {name(form.zone_garage?.garage?.summary)}
            {form.zone_garage?.owner_is_garage_owner ? ` · ${t('zone.ownerIsGarageOwner')}` : ''}
            {app.garage ? (
              <span className="ms-2 inline-flex items-center gap-2">
                <span dir="ltr">{app.garage.garage_no}</span>
                <StatusChip variant={app.garage.status === 'APPROVED' ? 'good' : 'warning'}>
                  {tf(`garages.status.${app.garage.status}`)}
                </StatusChip>
              </span>
            ) : null}
          </Section>
          <Section title={t('detail.drivers')}>
            {drivers.length === 0
              ? t('detail.noDriver')
              : drivers.map((d, i) => (
                  <span key={i} className="me-4 inline-flex items-center gap-1">
                    <StatusChip variant="neutral">{tf(`shift.${d.shift}`)}</StatusChip>
                    {d.who === 'owner' ? t('review.owner_driver') : name(d.summary)}
                  </span>
                ))}
          </Section>
        </>
      )}
      {documents ?? (
        <Section title={t('detail.documents')}>
          {app.documents.length === 0 ? (
            <span className="text-muted">{t('detail.noDocs')}</span>
          ) : (
            <DocumentList documents={app.documents} />
          )}
        </Section>
      )}
    </>
  )
}

/** A service request nobody has paid yet can still be withdrawn (it is not in the drafts list). */
function WithdrawRequest({ app }: { app: ApplicationDetail }) {
  const { t } = useTranslation('applications')
  const apiError = useApiError()
  const withdraw = useWithdrawDraft()
  const [asking, setAsking] = useState(false)
  if (app.state !== 'DRAFT' || !app.submitted_at) return null
  return (
    <Can perm={['application.create_counter', 'application.edit_draft']}>
      <div>
        <Button
          variant="destructive"
          className="min-h-11"
          disabled={withdraw.isPending}
          onClick={() => setAsking(true)}
        >
          {t('requested.withdraw')}
        </Button>
      </div>
      <ConfirmDialog
        open={asking}
        requireReason
        destructive
        title={t('requested.withdraw')}
        description={t('requested.withdrawHelp')}
        onCancel={() => setAsking(false)}
        onConfirm={(reason) => {
          setAsking(false)
          withdraw
            .mutateAsync({ id: app.id, reason })
            .then(() => toast.success(t('requested.withdrawn')))
            .catch((e: unknown) => toast.error(apiError(e)))
        }}
      />
    </Can>
  )
}

/** Read-only view of a submitted application: the Schedule I data, flags, documents, timeline. */
/** Form-1 is bought and not yet handed in: the operator who began it goes on from here (B-102). */
function ContinueEntry({ app }: { app: ApplicationDetail }) {
  const { t } = useTranslation('applications')
  if (!app.can_edit || app.state !== 'FORM_BOUGHT') return null
  return (
    <Button asChild>
      <Link to={`/applications/drafts/${app.id}`}>{t('detail.continue')}</Link>
    </Button>
  )
}

function Detail({ app }: { app: ApplicationDetail }) {
  const { t } = useTranslation('applications')
  const { t: tp } = useTranslation('finance')
  const apiError = useApiError()
  const lang = useLang()
  const timeline = useTimeline(app.id)
  const { style } = useUiStyle()
  const access = useAccess()
  const progress = useWorkflowProgress(style === 'nothi' ? app.id : undefined)
  if (style === 'nothi') {
    // the nothi file view (X12.4): the same sections as folder tabs, the timeline as the note sheet
    const notes: Note[] = (timeline.data ?? []).map((e) => ({
      id: String(e.id),
      who: t(`event.${e.event}`),
      when: `${formatDateTime(e.at, lang)}${e.actor_name ? ` · ${e.actor_name}` : ''}`,
      text: '',
    }))
    return (
      <div className="grid gap-4">
        <FileHead
          fileNo={app.application_no || t('list.noNumber')}
          line={t(`type.${app.type}`)}
          stamp={stepOf(progress.data?.steps)}
          meta={[
            { label: t('detail.state'), value: t(stateLabelKey(app)) },
            {
              label: t('detail.sla'),
              value: dueOn(app) ? formatDate(dueOn(app) as string, lang) : '—',
            },
            { label: t('detail.zone'), value: formatZone(app.op_zone_code, lang) || '—' },
            { label: t('detail.assistedBy'), value: app.assisted_by_name || '—' },
          ]}
          actions={
            <>
              <ContinueEntry app={app} />
              <Button asChild variant="outline">
                <Link to="/applications">{t('detail.back')}</Link>
              </Button>
              {app.state !== 'DRAFT' ? (
                <Button asChild variant="outline">
                  <Link to={`/applications/${app.id}/acknowledgement`}>{t('detail.print')}</Link>
                </Button>
              ) : null}
              {app.submitted_at && hasForm1(app.type) ? (
                <Button
                  variant="outline"
                  onClick={() =>
                    void openPdf(`/workflow/applications/${app.id}/form1/`).catch((e: unknown) =>
                      toast.error(apiError(e)),
                    )
                  }
                >
                  {t('detail.form1')}
                </Button>
              ) : null}
            </>
          }
        />
        <WithdrawRequest app={app} />
        <ChassisReviewBanner review={app.chassis_review} />
        <FileFolder
          tabs={[
            {
              id: 'file',
              label: t('nothi.tabs.file'),
              content: (
                <>
                  <RegistrationAreaPanel app={app} />
                  <RegistrationPanel application={app} />
                  <CollectionSection app={app} />
                  <RejectionActions application={app} />
                  <QuestionsPanel applicationId={app.id} />
                  <ApplicationSections app={app} documents={<></>} />
                </>
              ),
            },
            {
              id: 'documents',
              label: t('nothi.tabs.documents'),
              hidden: app.documents.length === 0,
              content: <DocumentList documents={app.documents} />,
            },
            {
              id: 'payments',
              label: t('nothi.tabs.payments'),
              hidden: !access.has('page.revenue'),
              content: <ApplicationPaymentsPanel applicationId={app.id} />,
            },
          ]}
          side={<NoteSheet title={t('nothi.noteSheet')} notes={notes} />}
        />
      </div>
    )
  }
  return (
    <div className="grid max-w-5xl gap-4">
      <PageHeader
        title={app.application_no || t('list.noNumber')}
        subtitle={t(`type.${app.type}`)}
        actions={
          <>
            <ContinueEntry app={app} />
            <Button asChild variant="outline">
              <Link to="/applications">{t('detail.back')}</Link>
            </Button>
            {app.state !== 'DRAFT' ? (
              <Button asChild variant="outline">
                <Link to={`/applications/${app.id}/acknowledgement`}>{t('detail.print')}</Link>
              </Button>
            ) : null}
            {app.submitted_at && hasForm1(app.type) ? (
              <Button
                variant="outline"
                onClick={() =>
                  void openPdf(`/workflow/applications/${app.id}/form1/`).catch((e: unknown) =>
                    toast.error(apiError(e)),
                  )
                }
              >
                {t('detail.form1')}
              </Button>
            ) : null}
          </>
        }
      />
      <section
        aria-label={t('detail.state')}
        className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-4"
      >
        <div>
          <p className="m-0 text-xs text-muted">{t('detail.state')}</p>
          <StatusChip variant="neutral">{t(stateLabelKey(app))}</StatusChip>
        </div>
        <div>
          <p className="m-0 text-xs text-muted">{t('detail.sla')}</p>
          <p className="m-0">{dueOn(app) ? formatDate(dueOn(app) as string, lang) : '—'}</p>
        </div>
        <div>
          <p className="m-0 text-xs text-muted">{t('detail.zone')}</p>
          <p className="m-0 inline-flex items-center gap-1.5">
            {app.op_zone_code ? (
              <>
                <span
                  aria-hidden
                  className="size-3.5 rounded-full border border-line"
                  style={{ backgroundColor: app.colour_hex ?? 'transparent' }}
                />
                {formatZone(app.op_zone_code, lang)}
              </>
            ) : (
              '—'
            )}
          </p>
        </div>
        <div>
          <p className="m-0 text-xs text-muted">{t('detail.assistedBy')}</p>
          <p className="m-0">{app.assisted_by_name || '—'}</p>
        </div>
      </section>

      <WithdrawRequest app={app} />
      <RegistrationAreaPanel app={app} />
      <RegistrationPanel application={app} />
      <CollectionSection app={app} />
      <RejectionActions application={app} />
      <ChassisReviewBanner review={app.chassis_review} />
      <QuestionsPanel applicationId={app.id} />
      <ApplicationSections app={app} />
      <Can perm="page.revenue">
        <Section title={tp('panel.title')}>
          <ApplicationPaymentsPanel applicationId={app.id} />
        </Section>
      </Can>
      <Section title={t('detail.timeline')}>
        <ol className="m-0 grid list-none gap-1 p-0">
          {(timeline.data ?? []).map((e) => (
            <li key={e.id}>
              <strong>{t(`event.${e.event}`)}</strong> · {formatDateTime(e.at, lang)}
              {e.actor_name ? ` · ${e.actor_name}` : ''}
            </li>
          ))}
        </ol>
      </Section>
    </div>
  )
}

export default function ApplicationDetailPage() {
  const { t } = useTranslation('applications')
  const apiError = useApiError()
  const { id } = useParams()
  const q = useApplication(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return (
      <ErrorState
        message={q.isError ? apiError(q.error) : t('detail.notFound')}
        onRetry={() => void q.refetch()}
      />
    )
  if (LICENCE_TYPES.includes(q.data.type))
    // X3.2: a licence application has its own generic review page
    return <Navigate to={`/licence-applications/${q.data.id}`} replace />
  return <Detail app={q.data} />
}

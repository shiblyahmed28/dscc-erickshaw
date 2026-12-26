import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { historyNote } from '@/features/approvals/historyNote'
import { AppointmentPanel } from '@/features/appointments/components/AppointmentPanel'
import { ChecklistPanel } from '@/features/checklists/components/ChecklistPanel'
import { CommitteePanel } from '@/features/committees/components/CommitteePanel'
import { IssuePanel } from '@/features/manufacturing/components/IssuePanel'
import { ManufacturerSections } from '@/features/manufacturing/components/ManufacturerSections'
import { useParams } from 'react-router'
import { toast } from 'sonner'
import { ApplicationPaymentsPanel } from '@/features/finance/components/ApplicationPaymentsPanel'
import { DrivingSections } from '@/features/driving/components/DrivingForm'
import {
  DrivingVerificationPanel,
  LearnerPermitPanel,
} from '@/features/driving/components/DrivingVerificationPanel'
import { GarageSections } from '@/features/garage/components/GarageForm'
import { GarageVerificationPanel } from '@/features/garage/components/GarageVerificationPanel'
import { Field } from '@/features/iam/components/fields'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import type { FileUrl } from '@/shared/files/useFileUrl'
import { formatDate, formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useUiStyle } from '@/shared/style/context'
import { DecisionBox, FileFolder, FileHead } from '@/features/nothi/FileView'
import { useLicenceAppReview, useLicenceAppReviewActions } from '../api/licenceAppApi'

type Asking = 'approve' | 'return' | 'reject' | null

/** The generic officer review of a licence application (X3.2): applicant in full, the form by
 * section, documents, payments, history and the open task's moves from the policy. */
export default function LicenceAppReviewPage() {
  const { t } = useTranslation('licences')
  const { t: ta } = useTranslation('applications')
  const { t: tw } = useTranslation('approvals')
  const { t: tc } = useTranslation('common')
  const { t: tn } = useTranslation('approvals', { keyPrefix: 'nothi' })
  const lang = useLang()
  const apiError = useApiError()
  const { id = '' } = useParams()
  const q = useLicenceAppReview(id)
  const { style } = useUiStyle()
  const { move, verify } = useLicenceAppReviewActions(id)
  const [asking, setAsking] = useState<Asking>(null)
  const [reasonBn, setReasonBn] = useState('')
  const [reasonEn, setReasonEn] = useState('')
  const [rejecting, setRejecting] = useState<string | null>(null)

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const app = q.data
  const pick = (v: { bn: string; en: string }) => (lang === 'bn' ? v.bn : v.en || v.bn)
  const failed = (e: unknown) => toast.error(apiError(e))
  const ok = () => toast.success(t('apps.review.done'))
  const openFile = (fileId: string) =>
    apiFetch<FileUrl>(`/core/files/${fileId}/url/`)
      .then(({ url }) => window.open(url, '_blank', 'noopener'))
      .catch(failed)
  const task = app.task
  const gateFailures = task?.gate_failures ?? []
  const sections = Object.entries(app.sections)
  // X6.1: the driving licence (the learner permit) has its own form and its own checks
  const driving = app.type === 'DRIVING_LICENCE'
  // X7.1: the garage and charging point licence has its own form and its own checks
  const garage = app.type === 'GARAGE_LICENCE'

  const flagsBlock =
    (app.flags ?? []).length > 0 ? (
      <div className="flex flex-wrap gap-2">
        {(app.flags ?? []).map((flag) => (
          <StatusChip key={flag} variant={flag === 'OVER_NID_LIMIT' ? 'critical' : 'warning'}>
            {ta(`flag.${flag}`)}
          </StatusChip>
        ))}
      </div>
    ) : null

  const issueBlock =
    app.type === 'MANUFACTURER_LICENCE' && app.state === 'AWAITING_ISSUE' ? (
      <Can perm="manufacturer.issue_licence">
        <IssuePanel applicationId={app.id} />
      </Can>
    ) : null

  // a larger quota is not called a model approval (B-106)
  const kind = app.model_change
    ? t(`manufacturer:apply.kind.${app.model_change}`)
    : ta(`type.${app.type}`)
  const applicantSection = app.applicant ? (
    <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
      <h2 className="m-0 text-base font-semibold">{t('apps.review.applicant')}</h2>
      <dl className="m-0 grid gap-3 sm:grid-cols-2">
        {(
          [
            [
              t('col.holder'),
              lang === 'bn'
                ? app.applicant.name_bn
                : app.applicant.name_en || app.applicant.name_bn,
            ],
            [t('apps.review.nid'), app.applicant.nid],
            [t('apps.review.mobile'), app.applicant.mobile],
            [t('apps.review.email'), app.applicant.email],
            [t('apps.review.address'), app.applicant.address],
          ] as const
        ).map(([label, value]) => (
          <div key={label}>
            <dt className="text-xs text-muted">{label}</dt>
            <dd className="m-0">{value || '—'}</dd>
          </div>
        ))}
      </dl>
    </section>
  ) : null

  const formSection = (
    <>
      <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
        <h2 className="m-0 text-base font-semibold">{t('apps.review.form')}</h2>
        {app.company ? (
          <p className="m-0">
            {pick({ bn: app.company.name_bn, en: app.company.name_en })} ·{' '}
            <span className="font-mono">{app.company.licence_no}</span>
            {app.company.target
              ? ` · ${pick(app.company.target.model)} · ${app.company.target.licence_no}`
              : ''}
          </p>
        ) : null}
        {app.company?.target ? (
          <p className="m-0" data-testid="quota-now">
            {t('manufacturer:apply.quotaNow', {
              used: formatNumber(app.company.target.quota_used ?? 0, lang),
              total: formatNumber(app.company.target.quota_total ?? 0, lang),
            })}
          </p>
        ) : null}
        {app.type === 'LICENCE_RENEWAL' && app.licence ? (
          <p className="m-0" data-testid="renewed-licence">
            {t('apps.review.renews')}: {t(`kinds.${app.licence.kind}`)} ·{' '}
            <span className="font-mono">{app.licence.licence_no}</span>
            {app.licence.subject && pick(app.licence.subject)
              ? ` · ${pick(app.licence.subject)}`
              : ''}
            {app.licence.valid_until
              ? ` · ${t('field.validUntil')} ${formatDate(app.licence.valid_until, lang)}`
              : ''}
          </p>
        ) : sections.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('apps.review.noForm')}</p>
        ) : app.type === 'MANUFACTURER_LICENCE' || app.model_change ? (
          <ManufacturerSections sections={app.sections} />
        ) : driving ? (
          <DrivingSections sections={app.sections} />
        ) : garage ? (
          <GarageSections sections={app.sections} />
        ) : (
          sections.map(([name, fields]) => (
            <div key={name} className="grid gap-1">
              <h3 className="m-0 text-sm font-semibold">{name}</h3>
              <dl className="m-0 grid gap-2 sm:grid-cols-2">
                {Object.entries(fields).map(([k, v]) => (
                  <div key={k}>
                    <dt className="text-xs text-muted">{k}</dt>
                    <dd className="m-0">{typeof v === 'object' ? JSON.stringify(v) : String(v)}</dd>
                  </div>
                ))}
              </dl>
            </div>
          ))
        )}
      </section>
    </>
  )

  const docsSection = (
    <>
      <section className="grid gap-2" aria-labelledby="licence-review-docs">
        <h2 id="licence-review-docs" className="m-0 text-base font-semibold">
          {t('apps.review.documents')}
        </h2>
        {app.documents.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('apps.review.noDocuments')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0">
            {app.documents.map((d) => (
              <li
                key={d.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface p-3"
              >
                <span>
                  {d.key ? t(`apps.docs.${d.key}`) : d.doc_type} · {d.file_name}
                  <span className="block text-xs text-muted">
                    {t(`apps.docStatus.${d.status}`)}
                    {d.status === 'REJECTED' && d.remarks ? `: ${d.remarks}` : ''}
                  </span>
                </span>
                <span className="flex flex-wrap gap-2">
                  {d.file_id ? (
                    <Button
                      variant="outline"
                      className="min-h-11"
                      onClick={() => void openFile(d.file_id ?? '')}
                    >
                      {t('apps.review.openFile')}
                    </Button>
                  ) : null}
                  {task ? (
                    <>
                      <Button
                        variant="outline"
                        className="min-h-11"
                        disabled={verify.isPending || d.status === 'VERIFIED'}
                        onClick={() =>
                          verify.mutate(
                            { docId: d.id, status: 'VERIFIED' },
                            { onSuccess: ok, onError: failed },
                          )
                        }
                      >
                        {t('apps.review.verify')}
                      </Button>
                      <Button
                        variant="outline"
                        className="min-h-11"
                        disabled={verify.isPending || d.status === 'REJECTED'}
                        onClick={() => setRejecting(d.id)}
                      >
                        {t('apps.review.rejectDoc')}
                      </Button>
                    </>
                  ) : null}
                </span>
              </li>
            ))}
          </ul>
        )}
        <ConfirmDialog
          open={rejecting !== null}
          title={t('apps.review.rejectDocTitle')}
          description={t('apps.review.rejectDocHint')}
          requireReason
          destructive
          confirmLabel={t('apps.review.rejectDoc')}
          onCancel={() => setRejecting(null)}
          onConfirm={(remarks) => {
            verify.mutate(
              { docId: rejecting ?? '', status: 'REJECTED', remarks },
              { onSuccess: ok, onError: failed },
            )
            setRejecting(null)
          }}
        />
      </section>
    </>
  )

  const checkPanels = (
    <>
      {/* X3.3: exams, visits and scored checklists of this application */}
      <Can perm="page.appointments">
        <AppointmentPanel applicationId={app.id} />
      </Can>
      <Can perm="page.checklists">
        <ChecklistPanel applicationId={app.id} />
      </Can>
      {/* X3.4: committee rounds and their minutes */}
      <Can perm="page.applications">
        <CommitteePanel applicationId={app.id} />
      </Can>
    </>
  )

  const paymentsSection = (
    <>
      <section className="grid gap-2" aria-label={t('apps.review.payments')}>
        <ApplicationPaymentsPanel applicationId={app.id} />
      </section>
    </>
  )

  const ownChecks = (
    <>
      {/* X6.1: the driving licence's own checks (the mock NID portal) and the learner permit */}
      {driving ? <DrivingVerificationPanel applicationId={app.id} /> : null}
      {driving ? <LearnerPermitPanel applicationId={app.id} /> : null}

      {/* X7.1: the garage application's own checks (the mock NID portal) */}
      {garage ? <GarageVerificationPanel applicationId={app.id} /> : null}
    </>
  )

  const taskSection = (
    <>
      <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
        <h2 className="m-0 text-base font-semibold">{t('apps.review.task')}</h2>
        {task ? (
          <>
            <p className="m-0">{lang === 'bn' ? task.step_bn : task.step_en}</p>
            {/* X7.2: the gates of the step (the CRO's decision waits for the site visit and the
                checklists); the officer sees why the approval is closed */}
            {gateFailures.length > 0 ? (
              <div role="alert" className="rounded-xl border border-warn bg-warn/10 p-3 text-sm">
                <p className="m-0 font-semibold">{t('apps.review.gates')}</p>
                <ul className="m-0 mt-1 list-disc ps-5">
                  {gateFailures.map((g) => (
                    <li key={g.gate}>{lang === 'bn' ? g.message_bn : g.message_en}</li>
                  ))}
                </ul>
              </div>
            ) : null}
            <Can perm="approval.act">
              <div className="flex flex-wrap gap-2">
                <Button
                  className="min-h-11"
                  disabled={move.isPending || gateFailures.length > 0}
                  onClick={() => setAsking('approve')}
                >
                  {t('apps.review.approve')}
                </Button>
                <Button
                  variant="outline"
                  className="min-h-11"
                  disabled={move.isPending}
                  onClick={() => setAsking('return')}
                >
                  {t('apps.review.return')}
                </Button>
                {task.allow_reject ? (
                  <Button
                    variant="destructive"
                    className="min-h-11"
                    disabled={move.isPending}
                    onClick={() => setAsking('reject')}
                  >
                    {t('apps.review.reject')}
                  </Button>
                ) : null}
              </div>
            </Can>
          </>
        ) : (
          <>
            <p className="m-0 text-sm text-muted">{t('apps.review.noTask')}</p>
            {(app.waiting_for ?? []).map((w) => (
              <p key={w.step_en} className="m-0">
                {t('apps.review.waitingFor', {
                  step: lang === 'bn' ? w.step_bn : w.step_en,
                  role: lang === 'bn' ? w.role_bn : w.role_en,
                })}
              </p>
            ))}
          </>
        )}
      </section>
    </>
  )

  const historySection = (
    <>
      <section className="grid gap-2" aria-labelledby="licence-review-history">
        <h2 id="licence-review-history" className="m-0 text-base font-semibold">
          {t('apps.review.history')}
        </h2>
        <ol className="m-0 grid list-none gap-1 p-0">
          {app.history.map((h) => (
            <li key={`${h.state}-${h.at}`} className="text-sm">
              {pick(h.label)} · <span className="text-muted">{formatDateTime(h.at, lang)}</span>
              {h.note ? ` · ${historyNote(h.note, tw)}` : ''}
            </li>
          ))}
        </ol>
      </section>
    </>
  )

  const dialogs = (
    <>
      <ConfirmDialog
        open={asking === 'approve' || asking === 'return'}
        title={asking === 'return' ? t('apps.review.return') : t('apps.review.approve')}
        description={
          asking === 'return' ? t('apps.review.returnHelp') : t('apps.review.approveHelp')
        }
        requireReason={asking === 'return'}
        onCancel={() => setAsking(null)}
        onConfirm={(reason) => {
          if (task)
            move.mutate(
              {
                taskId: task.id,
                move:
                  asking === 'return'
                    ? { kind: 'return', reason }
                    : { kind: 'approve', comment: reason },
              },
              { onSuccess: ok, onError: failed },
            )
          setAsking(null)
        }}
      />
      {asking === 'reject' && task ? (
        <section
          className="grid gap-3 rounded-xl border border-critical p-4"
          aria-label={t('apps.review.reject')}
        >
          <p className="m-0 text-sm">{t('apps.review.rejectHelp')}</p>
          <Field label={t('apps.review.reasonBn')}>
            {(fid) => (
              <Input
                id={fid}
                className="min-h-11"
                value={reasonBn}
                onChange={(e) => setReasonBn(e.target.value)}
              />
            )}
          </Field>
          <Field label={t('apps.review.reasonEn')}>
            {(fid) => (
              <Input
                id={fid}
                className="min-h-11"
                value={reasonEn}
                onChange={(e) => setReasonEn(e.target.value)}
              />
            )}
          </Field>
          <div className="flex gap-2">
            <Button
              variant="destructive"
              className="min-h-11"
              disabled={move.isPending}
              onClick={() => {
                move.mutate(
                  {
                    taskId: task.id,
                    move: { kind: 'reject', reason_bn: reasonBn, reason_en: reasonEn },
                  },
                  { onSuccess: ok, onError: failed },
                )
                setAsking(null)
              }}
            >
              {t('apps.review.reject')}
            </Button>
            <Button variant="outline" className="min-h-11" onClick={() => setAsking(null)}>
              {tc('action.cancel')}
            </Button>
          </div>
        </section>
      ) : null}
    </>
  )

  if (style === 'nothi') {
    // the nothi file view (X12.4): the same sections as folder tabs, the decision in its own box
    return (
      <div className="grid gap-4">
        <FileHead
          fileNo={app.application_no || kind}
          line={kind}
          meta={[{ label: ta('detail.state'), value: pick(app.state_label) }]}
        />
        {flagsBlock}
        {issueBlock}
        <FileFolder
          tabs={[
            {
              id: 'file',
              label: tn('tabs.file'),
              content: (
                <>
                  {applicantSection}
                  {formSection}
                </>
              ),
            },
            {
              id: 'documents',
              label: tn('tabs.documents'),
              hidden: app.documents.length === 0,
              content: docsSection,
            },
            {
              id: 'checks',
              label: tn('tabs.checks'),
              content: (
                <>
                  {checkPanels}
                  {ownChecks}
                </>
              ),
            },
            { id: 'payments', label: tn('tabs.payments'), content: paymentsSection },
            {
              id: 'history',
              label: tn('tabs.history'),
              hidden: app.history.length === 0,
              content: historySection,
            },
          ]}
          side={<DecisionBox title={tn('decision')}>{taskSection}</DecisionBox>}
        />
        {dialogs}
      </div>
    )
  }

  return (
    <div className="grid gap-4">
      <PageHeader
        title={app.application_no || kind}
        subtitle={`${kind} · ${pick(app.state_label)}`}
      />
      {flagsBlock}
      {issueBlock}
      {applicantSection}
      {formSection}
      {docsSection}
      {checkPanels}
      {paymentsSection}
      {ownChecks}
      {taskSection}
      {historySection}
      {dialogs}
    </div>
  )
}

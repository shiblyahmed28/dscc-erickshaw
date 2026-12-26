import { hasForm1 } from '@/features/applications/states'
import { FeeBreakdown } from '@/features/finance/components/FeeBreakdown'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { openPdf } from '@/features/fitness/api/fitnessApi'
import { citizenReceipt } from '@/features/finance/api/paymentApi'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatDateTime, formatMoney, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  useCitizenApplication,
  useCitizenTimeline,
  useWithdrawApplication,
} from '../api/citizenApi'
import { PlateZoneNote } from '@/features/applications/components/PlateZoneNote'
import { CitizenAppeal } from '@/features/appeals/components/CitizenAppeal'
import { InspectionOutcome } from '@/features/fitness/components/InspectionOutcome'
import { isEditableDraft } from '../drafts'
import { ReturnedAndQuestions } from '../components/ReturnedAndQuestions'
import { NextStepWork } from '../components/NextStepBox'
import { StateChip } from '../components/StateChip'
import { BookingPanel } from '@/features/police/components/BookingPanel'
import { Tracker } from '../components/Tracker'

function Timeline({ id }: { id: string }) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  const q = useCitizenTimeline(id)
  if (q.isLoading) return <LoadingState />
  const rows = q.data ?? []
  return (
    <ol className="m-0 grid list-none gap-3 p-0" aria-label={t('detail.timeline')}>
      {rows.map((e, i) => (
        <li key={`${e.event}-${i}`} className="grid gap-0.5 border-s-2 border-line ps-3">
          <span className="font-semibold">
            {pickLang(e as unknown as Record<string, unknown>, 'title', lang)}
          </span>
          <time dateTime={e.at} className="text-xs text-muted">
            {formatDateTime(e.at, lang)} · {t(`detail.by.${e.by}`)}
          </time>
          {e.sla_due_on ? (
            <span className="text-xs">
              {t('detail.decisionBy', { date: formatDate(e.sla_due_on, lang) })}
            </span>
          ) : null}
        </li>
      ))}
    </ol>
  )
}

/** Status, the decision date, fee, a citizen-safe timeline and withdraw while it is allowed. */
export default function ApplicationDetailPage() {
  const { t } = useTranslation('citizen')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const { id } = useParams()
  const q = useCitizenApplication(id)
  const withdraw = useWithdrawApplication(id ?? '')
  const [asking, setAsking] = useState(false)

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return (
      <ErrorState
        message={q.isError ? apiError(q.error) : t('detail.notFound')}
        onRetry={() => void q.refetch()}
      />
    )
  const a = q.data
  const vehicle = a.form_data.vehicle?.summary as { chassis_no?: string } | undefined
  const zone = a.form_data.zone_garage?.zone_summary as
    { code: string; name_bn: string; name_en: string } | undefined

  return (
    <div className="grid gap-4">
      <PageHeader title={a.application_no || ta('list.noNumber')} subtitle={ta(`type.${a.type}`)} />
      <section
        aria-label={t('detail.status')}
        className="grid gap-2 rounded-xl border border-line bg-surface p-4"
      >
        <div className="flex flex-wrap items-center gap-2">
          <StateChip state={a.state} submittedAt={a.submitted_at} />
          {a.sla_due_on ? (
            <span className="text-sm">
              {t('detail.decisionBy', { date: formatDate(a.sla_due_on, lang) })}
            </span>
          ) : null}
        </div>
        <dl className="m-0 grid gap-2 text-sm">
          <div>
            <dt className="text-xs text-muted">{t('detail.vehicle')}</dt>
            <dd className="m-0" dir="ltr">
              {a.chassis_no || vehicle?.chassis_no || '—'}
            </dd>
          </div>
          {zone ? (
            <div>
              <dt className="text-xs text-muted">{t('detail.zone')}</dt>
              <dd className="m-0">{`${zone.code} · ${pickLang(zone as unknown as Record<string, unknown>, 'name', lang)}`}</dd>
              <PlateZoneNote zone={a.form_data.zone_garage?.plate_zone} />
            </div>
          ) : null}
          {a.form_fee ? (
            <div>
              <dt className="text-xs text-muted">{t('detail.fee')}</dt>
              <dd className="m-0">
                {a.form_fee.amount ? formatMoney(a.form_fee.amount, lang) : '—'} ·{' '}
                {t(`detail.feeStatus.${a.form_fee.status}`)}
              </dd>
              {a.form_fee.breakdown ? (
                <dd className="m-0 mt-2">
                  <FeeBreakdown summary={a.form_fee.breakdown} />
                </dd>
              ) : null}
            </div>
          ) : null}
        </dl>
        {isEditableDraft(a) ? (
          <Button asChild className="min-h-11 justify-self-start">
            <Link to={`/apply/${a.id}`}>
              {a.state === 'DRAFT' ? t('detail.buyForm') : t('detail.continue')}
            </Link>
          </Button>
        ) : null}
        {a.state === 'FORM_BOUGHT' && a.form_purchase?.valid_until ? (
          <p className="m-0 text-sm text-muted">
            {t('detail.formValidUntil', { date: formatDate(a.form_purchase.valid_until, lang) })}
          </p>
        ) : null}
        {a.submitted_at && hasForm1(a.type) ? (
          <Button
            variant="outline"
            className="min-h-11 justify-self-start"
            onClick={() =>
              void openPdf(`/citizen/applications/${a.id}/form1/`).catch((e: unknown) =>
                toast.error(apiError(e)),
              )
            }
          >
            {t('detail.form1')}
          </Button>
        ) : null}
        {a.form4_available ? (
          <Button
            variant="outline"
            className="min-h-11 justify-self-start"
            onClick={() =>
              void openPdf(`/citizen/applications/${a.id}/form4/`).catch((e: unknown) =>
                toast.error(apiError(e)),
              )
            }
          >
            {t('detail.form4')}
          </Button>
        ) : null}
        {a.form_purchase?.payment_no ? (
          <Button
            variant="outline"
            className="min-h-11 justify-self-start"
            onClick={() => void citizenReceipt(a.form_purchase?.payment_no ?? '')}
          >
            {t('detail.formReceipt')}
          </Button>
        ) : null}
        {a.can_withdraw ? (
          <Button
            variant="outline"
            className="min-h-11 justify-self-start"
            onClick={() => setAsking(true)}
          >
            {t('detail.withdraw')}
          </Button>
        ) : null}
      </section>
      {a.state === 'DRAFT' && !a.submitted_at ? null : <Tracker id={a.id} />}
      <NextStepWork />
      {a.state === 'FITNESS_FEE_PAID' ||
      a.state === 'INSPECTION_SCHEDULED' ||
      a.state === 'FITNESS_FAILED' ? (
        <BookingPanel applicationId={a.id} />
      ) : null}
      <ReturnedAndQuestions app={a} />
      {a.state === 'DRAFT' ? null : <InspectionOutcome applicationId={a.id} />}
      {a.state === 'REJECTED' || a.state === 'APPEALED' ? (
        <CitizenAppeal applicationId={a.id} />
      ) : null}
      <section aria-label={t('detail.timeline')} className="grid gap-2">
        <h3 className="m-0 text-sm font-semibold">{t('detail.timeline')}</h3>
        <Timeline id={a.id} />
      </section>
      {asking ? (
        <ConfirmDialog
          open
          requireReason
          destructive
          title={t('detail.withdrawTitle')}
          confirmLabel={t('detail.withdraw')}
          onCancel={() => setAsking(false)}
          onConfirm={(reason) => {
            setAsking(false)
            withdraw
              .mutateAsync({ reason })
              .then(() => toast.success(t('detail.withdrawn')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      ) : null}
    </div>
  )
}

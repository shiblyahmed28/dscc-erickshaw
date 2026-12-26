import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { ChecklistPanel } from '@/features/checklists/components/ChecklistPanel'
import { useRuns } from '@/features/checklists/api/checklistApi'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatClock, formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  useDrivingExamActions,
  useDrivingExamList,
  useDrivingExamSummary,
  useExamSlots,
} from '../api/drivingExamApi'

const STATE_VARIANT: Record<string, ChipVariant> = {
  ISSUED: 'warning',
  EXAM_SCHEDULED: 'warning',
  EXAM_PASSED: 'good',
  EXAM_FAILED: 'critical',
  REJECTED: 'critical',
}

/** The examiner's screen (X6.2): the driving applications waiting for a time or for a result.
 *
 * The applicant is shown in full (ADR-X01): nothing is masked on a staff screen. */
export default function DrivingExamPage() {
  const { t } = useTranslation('driving')
  const apiError = useApiError()
  const list = useDrivingExamList()
  const [openId, setOpenId] = useState<string | null>(null)

  return (
    <div className="grid gap-4">
      <PageHeader title={t('exam.title')} subtitle={t('exam.subtitle')} />
      {list.isLoading ? (
        <LoadingState />
      ) : list.isError ? (
        <ErrorState message={apiError(list.error)} onRetry={() => void list.refetch()} />
      ) : (list.data?.rows?.length ?? 0) === 0 ? (
        <EmptyState title={t('exam.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {list.data?.rows.map((row) => (
            <li key={row.id} className="grid gap-2 rounded-xl border border-line bg-surface p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold">
                  {row.application_no} · {row.applicant_name}
                </span>
                <StatusChip variant={STATE_VARIANT[row.state] ?? 'neutral'}>
                  {t(`exam.state.${row.state}`, { defaultValue: row.state })}
                </StatusChip>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setOpenId(openId === row.id ? null : row.id)}
                >
                  {t('exam.open')}
                </Button>
                <Can perm="page.applications">
                  <Link
                    to={`/licence-applications/${row.id}`}
                    className="inline-flex min-h-11 content-center underline"
                  >
                    {t('exam.openApplication')}
                  </Link>
                </Can>
              </div>
              {openId === row.id ? <ExamPanel applicationId={row.id} /> : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** The exam of one application: the rules in force, the booking and the attempts. */
export function ExamPanel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('driving')
  const lang = useLang()
  const apiError = useApiError()
  const summary = useDrivingExamSummary(applicationId)
  const [booking, setBooking] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const [slot, setSlot] = useState('')
  const slots = useExamSlots(undefined, booking)
  const failed = (e: unknown) => toast.error(apiError(e))

  if (summary.isLoading) return <LoadingState />
  if (summary.isError || !summary.data)
    return <ErrorState message={apiError(summary.error)} onRetry={() => void summary.refetch()} />
  const data = summary.data
  const booked = Boolean(data.appointment?.id)
  const passed = data.last_outcome === 'PASS'

  return (
    <div className="grid gap-3">
      <dl className="m-0 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-muted">{t('exam.permitValid')}</dt>
          <dd className="m-0 font-medium">{data.permit_valid ? t('exam.yes') : t('exam.no')}</dd>
        </div>
        <div>
          <dt className="text-muted">{t('exam.attempts')}</dt>
          <dd className="m-0 font-medium">
            {formatNumber(data.attempts_made, lang)} / {formatNumber(data.max_attempts, lang)}
          </dd>
        </div>
        <div>
          <dt className="text-muted">{t('exam.waitDays')}</dt>
          <dd className="m-0 font-medium">{formatNumber(data.retake_wait_days, lang)}</dd>
        </div>
        <div>
          <dt className="text-muted">{t('exam.passPercent')}</dt>
          <dd className="m-0 font-medium">{formatNumber(data.pass_percent, lang)}</dd>
        </div>
      </dl>

      {booked ? (
        <p className="m-0 text-sm">
          {t('exam.bookedAt', {
            date: data.appointment.date ? formatDate(data.appointment.date, lang) : '',
            time: formatClock(data.appointment.start_time, lang),
            place:
              (lang === 'bn' ? data.appointment.place_name_bn : data.appointment.place_name_en) ||
              '',
          })}
        </p>
      ) : (
        <p className="m-0 text-sm text-muted">{t('exam.notBooked')}</p>
      )}

      {data.retake_available_on ? (
        <p className="m-0 text-sm text-warn">
          {t('exam.nextAttemptOn', { date: formatDate(data.retake_available_on, lang) })}
        </p>
      ) : null}

      {data.attempts.length > 0 ? (
        <ul className="m-0 grid list-none gap-1 p-0 text-sm">
          {data.attempts.map((a) => (
            <li key={a.id} className="flex flex-wrap items-center gap-2">
              <span className="font-mono">#{formatNumber(a.attempt_no, lang)}</span>
              <span>{formatDate(a.exam_date, lang)}</span>
              <StatusChip variant={a.outcome === 'PASS' ? 'good' : 'critical'}>
                {t(`exam.outcome.${a.outcome}`, { defaultValue: a.outcome })}
              </StatusChip>
            </li>
          ))}
        </ul>
      ) : null}

      <Can perm="appointment.schedule">
        {booked && data.sheet_waiting ? null : booked ? (
          <Button
            variant="outline"
            className="min-h-11 justify-self-start"
            onClick={() => setCancelling(true)}
          >
            {t('exam.cancelBooking')}
          </Button>
        ) : passed ? null : (
          <Button
            className="min-h-11 justify-self-start"
            disabled={!data.can_attempt}
            onClick={() => setBooking((v) => !v)}
          >
            {t('exam.book')}
          </Button>
        )}
      </Can>

      {booking ? (
        <ExamBooking
          applicationId={applicationId}
          slot={slot}
          onSlot={setSlot}
          slots={(slots.data ?? []).map((s) => ({
            id: s.id,
            date: s.date,
            start_time: s.start_time,
            place: lang === 'bn' ? s.place_name_bn : s.place_name_en || s.place_name_bn,
            booked: s.booked,
            capacity: s.capacity,
          }))}
          onDone={() => setBooking(false)}
          onError={failed}
        />
      ) : null}

      <Can perm="checklist.fill">
        <ChecklistPanel
          applicationId={applicationId}
          closed={data.can_attempt && !data.sheet_waiting ? [] : ['DL_EXAM']}
        />
        {data.sheet_waiting ? (
          <p className="m-0 text-sm text-warn">{t('exam.sheetWaiting')}</p>
        ) : null}
        <ExamResult
          applicationId={applicationId}
          appointmentId={data.sheet_waiting ? undefined : data.appointment?.id}
          recorded={data.attempts.map((a) => a.run_id)}
          passed={passed}
          onError={failed}
        />
      </Can>

      <ExamCancel
        applicationId={applicationId}
        open={cancelling}
        onOpenChange={setCancelling}
        onError={failed}
      />
    </div>
  )
}

/** The result of the exam: the signed score sheet becomes the attempt (X6.2).
 *
 * The marks are written on the score sheet itself (X3.3's checklist screen); this records the
 * attempt, which is what the retake rules read. An absence is written here too. */
function ExamResult({
  applicationId,
  appointmentId,
  recorded,
  passed,
  onError,
}: {
  applicationId: string
  appointmentId?: string
  recorded: string[]
  passed: boolean
  onError: (e: unknown) => void
}) {
  const { t } = useTranslation('driving')
  const runs = useRuns(applicationId)
  const { attempt, absence } = useDrivingExamActions()
  const signed = (runs.data ?? []).filter((r) => r.kind === 'DL_EXAM' && r.status === 'SIGNED')
  // an absent applicant has no score sheet: the absence must be recordable on its own
  if (signed.length === 0 && !appointmentId) return null
  return (
    <section className="grid gap-2">
      <h3 className="m-0 text-sm font-semibold">{t('exam.recordResult')}</h3>
      <ul className="m-0 grid list-none gap-1 p-0 text-sm">
        {signed.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center gap-2">
            <Link to={`/checklists/runs/${r.id}`} className="min-h-11 content-center underline">
              {t('exam.scoreSheet')}
            </Link>
            {r.result ? (
              <StatusChip variant={r.result === 'PASS' ? 'good' : 'critical'}>
                {t(`exam.outcome.${r.result}`, { defaultValue: r.result })}
              </StatusChip>
            ) : null}
            {passed || recorded.includes(r.id) ? null : (
              <Button
                variant="outline"
                className="min-h-11"
                disabled={attempt.isPending}
                onClick={() =>
                  attempt.mutate(
                    { applicationId, run: r.id },
                    { onSuccess: () => undefined, onError },
                  )
                }
              >
                {t('exam.recordAttempt')}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {appointmentId ? (
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          disabled={absence.isPending}
          onClick={() => absence.mutate({ applicationId, appointment: appointmentId }, { onError })}
        >
          {t('exam.recordAbsence')}
        </Button>
      ) : null}
    </section>
  )
}

/** The slot picker and the booking button (X3.3's slots are the only way to give a time). */
function ExamBooking({
  applicationId,
  slot,
  onSlot,
  slots,
  onDone,
  onError,
}: {
  applicationId: string
  slot: string
  onSlot: (value: string) => void
  slots: {
    id: string
    date: string
    start_time?: string | null
    place: string
    booked: number
    capacity: number
  }[]
  onDone: () => void
  onError: (e: unknown) => void
}) {
  const { t } = useTranslation('driving')
  const lang = useLang()
  const { book } = useDrivingExamActions()
  return (
    <div className="grid gap-2">
      <label className="grid gap-1 text-sm" htmlFor="exam-slot">
        {t('exam.slot')}
        <select
          id="exam-slot"
          className="min-h-11 rounded-md border bg-background px-2"
          value={slot}
          onChange={(e) => onSlot(e.target.value)}
        >
          <option value="">{t('exam.chooseSlot')}</option>
          {slots.map((s) => (
            <option key={s.id} value={s.id}>
              {formatDate(s.date, lang)} {formatClock(s.start_time, lang)} · {s.place} ·{' '}
              {formatNumber(s.booked, lang)}/{formatNumber(s.capacity, lang)}
            </option>
          ))}
        </select>
      </label>
      <Button
        className="min-h-11 justify-self-start"
        disabled={!slot || book.isPending}
        onClick={() =>
          book.mutate(
            { applicationId, slot },
            {
              onSuccess: () => {
                onSlot('')
                onDone()
              },
              onError,
            },
          )
        }
      >
        {t('exam.confirmBooking')}
      </Button>
    </div>
  )
}

/** The cancellation of a booked exam; the reason is asked for. */
function ExamCancel({
  applicationId,
  open,
  onOpenChange,
  onError,
}: {
  applicationId: string
  open: boolean
  onOpenChange: (open: boolean) => void
  onError: (e: unknown) => void
}) {
  const { t } = useTranslation('driving')
  const { cancel } = useDrivingExamActions()
  return (
    <ConfirmDialog
      open={open}
      title={t('exam.cancelBooking')}
      description={t('exam.cancelBookingHelp')}
      requireReason
      destructive
      onCancel={() => onOpenChange(false)}
      onConfirm={(reason) => {
        onOpenChange(false)
        cancel.mutate({ applicationId, reason }, { onError })
      }}
    />
  )
}

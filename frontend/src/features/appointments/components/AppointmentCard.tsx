import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { useDemoDates } from '@/shared/auth/useDemoDates'
import { ChecklistPanel } from '@/features/checklists/components/ChecklistPanel'
import { TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type Appointment,
  todayIso,
  useAppointmentActions,
  useOfficers,
} from '../api/appointmentApi'
import { OfficerPicker } from './OfficerPicker'
import { TimeForm } from './TimeForm'

/** Reasons the system writes when an application ends; anything else is what an officer typed. */
const SYSTEM_REASONS = ['APPLICATION_REJECTED', 'APPLICATION_WITHDRAWN', 'APPLICATION_CANCELLED']

const VARIANT: Record<string, ChipVariant> = {
  SCHEDULED: 'warning',
  DONE: 'good',
  MISSED: 'critical',
  CANCELLED: 'neutral',
}

/** One appointment with what the officer may do to it. */
export function AppointmentCard({
  appointment: a,
  showApplication = false,
}: {
  appointment: Appointment
  showApplication?: boolean
}) {
  const { t } = useTranslation('appointments')
  const lang = useLang()
  const apiError = useApiError()
  const { reschedule, cancel, outcome } = useAppointmentActions()
  const [moving, setMoving] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const [reason, setReason] = useState('')
  const [officers, setOfficers] = useState<string[]>([])
  const [lists, setLists] = useState(false)
  const demoDates = useDemoDates()
  const staff = useOfficers(moving)
  const failed = (e: unknown) => toast.error(apiError(e))
  const ok = () => toast.success(t('saved'))
  const clock = (v: string | null) =>
    v ? (lang === 'bn' ? toBnDigits(v.slice(0, 5)) : v.slice(0, 5)) : ''
  const place = (lang === 'bn' ? a.place_name_bn : a.place_name_en) || a.location
  const scheduled = a.status === 'SCHEDULED'
  const applicationLabel = `${a.application.application_no} · ${
    lang === 'bn'
      ? a.application.applicant_bn
      : a.application.applicant_en || a.application.applicant_bn
  }`
  const due = demoDates || a.date <= todayIso()
  // an officer who lost the role cannot be ticked off: a move leaves them out (the server refuses
  // an officer who may not be assigned). Without the list, the officers stay as they are.
  const assignable = staff.data?.map((o) => o.id)
  const gone = assignable ? a.officers.filter((o) => !assignable.includes(o.id)) : []

  return (
    <li className="grid gap-2 rounded-xl border border-line bg-surface p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold">
          {t(`purpose.${a.purpose}`)} · {formatDate(a.date, lang)} {clock(a.start_time)}
        </span>
        <StatusChip variant={VARIANT[a.status] ?? 'neutral'}>{t(`status.${a.status}`)}</StatusChip>
      </div>
      {showApplication ? (
        <Can
          perm={['page.applications', 'page.approvals']}
          fallback={<span className="font-medium">{applicationLabel}</span>}
        >
          <Link
            to={`/licence-applications/${a.application.id}`}
            className="inline-block min-h-11 content-center underline"
          >
            {applicationLabel}
          </Link>
        </Can>
      ) : null}
      <span className="text-sm text-muted">
        {place}
        {a.officers.length > 0 ? ` · ${a.officers.map((o) => o.name).join(', ')}` : ''}
        {a.reschedule_count > 0
          ? ` · ${t('field.moved', { n: formatNumber(a.reschedule_count, lang) })}`
          : ''}
        {a.reason
          ? ` · ${SYSTEM_REASONS.includes(a.reason) ? t(`systemReason.${a.reason}`) : a.reason}`
          : ''}
      </span>
      {showApplication ? (
        <Can perm="page.checklists">
          <Button
            variant="outline"
            className="min-h-11 justify-self-start"
            aria-expanded={lists}
            onClick={() => setLists((v) => !v)}
          >
            {t('checklist.panel')}
          </Button>
          {lists ? <ChecklistPanel applicationId={a.application.id} /> : null}
        </Can>
      ) : null}
      {scheduled ? (
        <Can perm="appointment.schedule">
          {moving ? (
            <div className="grid gap-3">
              <OfficerPicker options={staff.data ?? []} value={officers} onChange={setOfficers} />
              {gone.length > 0 ? (
                <p className="m-0 text-sm text-muted">
                  {t('officersGone', { names: gone.map((o) => o.name).join(', ') })}
                </p>
              ) : null}
              <TextField
                label={t('field.reason')}
                value={reason}
                maxLength={300}
                onChange={(e) => setReason(e.target.value)}
              />
              <TimeForm
                purpose={a.purpose}
                busy={reschedule.isPending || staff.isLoading}
                submitLabel={t('save')}
                allowKeep
                onCancel={() => setMoving(false)}
                onSubmit={(time) =>
                  reschedule.mutate(
                    {
                      id: a.id,
                      reason,
                      ...(assignable
                        ? { officers: officers.filter((id) => assignable.includes(id)) }
                        : {}),
                      ...time,
                    },
                    {
                      onSuccess: () => {
                        ok()
                        setMoving(false)
                      },
                      onError: failed,
                    },
                  )
                }
              />
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                className="min-h-11"
                onClick={() => {
                  setOfficers(a.officers.map((o) => o.id))
                  setReason('')
                  setMoving(true)
                }}
              >
                {t('move')}
              </Button>
              <Button variant="outline" className="min-h-11" onClick={() => setCancelling(true)}>
                {t('cancel')}
              </Button>
              {due ? (
                <>
                  <Button
                    variant="outline"
                    className="min-h-11"
                    disabled={outcome.isPending}
                    onClick={() =>
                      outcome.mutate(
                        { id: a.id, status: 'DONE' },
                        { onSuccess: ok, onError: failed },
                      )
                    }
                  >
                    {t('markDone')}
                  </Button>
                  <Button
                    variant="outline"
                    className="min-h-11"
                    disabled={outcome.isPending}
                    onClick={() =>
                      outcome.mutate(
                        { id: a.id, status: 'MISSED' },
                        { onSuccess: ok, onError: failed },
                      )
                    }
                  >
                    {t('markMissed')}
                  </Button>
                </>
              ) : null}
            </div>
          )}
        </Can>
      ) : null}
      <ConfirmDialog
        open={cancelling}
        title={t('cancel')}
        description={t('cancelHelp')}
        requireReason
        destructive
        onCancel={() => setCancelling(false)}
        onConfirm={(reason) => {
          cancel.mutate({ id: a.id, reason }, { onSuccess: ok, onError: failed })
          setCancelling(false)
        }}
      />
    </li>
  )
}

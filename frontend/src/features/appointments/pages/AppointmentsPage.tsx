import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Field } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Input } from '@/shared/components/ui/input'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { todayIso, useAppointments } from '../api/appointmentApi'
import { AppointmentCard } from '../components/AppointmentCard'

/** "My appointments": a day-by-day list of exams and visits (X3.3). */
export default function AppointmentsPage() {
  const { t } = useTranslation('appointments')
  const lang = useLang()
  const apiError = useApiError()
  const [mine, setMine] = useState(true)
  const [from, setFrom] = useState(todayIso)
  const q = useAppointments({ mine, from })
  const days = [...new Set((q.data ?? []).map((a) => a.date))]

  return (
    <div className="grid gap-4">
      <PageHeader title={t('title')} />
      <div className="flex flex-wrap items-end gap-4">
        <Field label={t('from')}>
          {(id) => (
            <Input
              id={id}
              type="date"
              className="min-h-11"
              value={from}
              onChange={(e) => setFrom(e.target.value)}
            />
          )}
        </Field>
        <label className="flex min-h-11 items-center gap-2">
          <input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} />
          {t('mine')}
        </label>
      </div>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : days.length === 0 ? (
        <EmptyState title={t('none')} />
      ) : (
        days.map((day) => (
          <section key={day} className="grid gap-2">
            <h2 className="m-0 text-base font-semibold">{formatDate(day, lang)}</h2>
            <ul className="m-0 grid list-none gap-2 p-0">
              {(q.data ?? [])
                .filter((a) => a.date === day)
                .map((a) => (
                  <AppointmentCard key={a.id} appointment={a} showApplication />
                ))}
            </ul>
          </section>
        ))
      )}
    </div>
  )
}

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { Button } from '@/shared/components/ui/button'
import {
  type AppointmentPurpose,
  useAppointmentActions,
  useAppointments,
  useApplicationOptions,
  useOfficers,
} from '../api/appointmentApi'
import { AppointmentCard } from './AppointmentCard'
import { OfficerPicker } from './OfficerPicker'
import { TimeForm } from './TimeForm'

/** The appointments of one licence application, and setting a new one (X3.3). */
export function AppointmentPanel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('appointments')
  const apiError = useApiError()
  const list = useAppointments({ application: applicationId })
  const options = useApplicationOptions(applicationId)
  const { schedule } = useAppointmentActions()
  const [adding, setAdding] = useState(false)
  const [purpose, setPurpose] = useState<AppointmentPurpose | ''>('')
  const [officers, setOfficers] = useState<string[]>([])
  const staff = useOfficers(adding)
  const purposes = (options.data?.purposes ?? []) as AppointmentPurpose[]
  const chosen = purpose || purposes[0] || ''

  return (
    <section className="grid gap-2" aria-labelledby="appointments-panel">
      <h2 id="appointments-panel" className="m-0 text-base font-semibold">
        {t('panel')}
      </h2>
      {list.data && list.data.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('none')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {(list.data ?? []).map((a) => (
            <AppointmentCard key={a.id} appointment={a} />
          ))}
        </ul>
      )}
      <Can perm="appointment.schedule">
        {options.data?.open && purposes.length > 0 ? (
          adding && chosen ? (
            <div className="grid gap-3 rounded-xl border border-line bg-surface p-3">
              {purposes.length > 1 ? (
                <Field label={t('field.purpose')}>
                  {(id) => (
                    <select
                      id={id}
                      className={selectClass}
                      value={chosen}
                      onChange={(e) => setPurpose(e.target.value as AppointmentPurpose)}
                    >
                      {purposes.map((p) => (
                        <option key={p} value={p}>
                          {t(`purpose.${p}`)}
                        </option>
                      ))}
                    </select>
                  )}
                </Field>
              ) : null}
              <OfficerPicker options={staff.data ?? []} value={officers} onChange={setOfficers} />
              <TimeForm
                key={chosen}
                purpose={chosen}
                busy={schedule.isPending}
                submitLabel={t('schedule')}
                onCancel={() => setAdding(false)}
                onSubmit={(time) =>
                  schedule.mutate(
                    { application: applicationId, purpose: chosen, officers, ...time },
                    {
                      onSuccess: () => {
                        toast.success(t('saved'))
                        setAdding(false)
                        setOfficers([])
                      },
                      onError: (e) => toast.error(apiError(e)),
                    },
                  )
                }
              />
            </div>
          ) : (
            <Button
              variant="outline"
              className="min-h-11 justify-self-start"
              onClick={() => setAdding(true)}
            >
              {t('schedule')}
            </Button>
          )
        ) : null}
      </Can>
    </section>
  )
}

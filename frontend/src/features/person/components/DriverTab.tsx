import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { Button } from '@/shared/components/ui/button'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { usePersonActions } from '../api/personApi'
import type { DriverProfile } from '../types'

const BLOOD = ['', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
const TRAINING = ['NONE', 'ENROLLED', 'COMPLETED']

/** Driver profile fields (number is system-generated and read-only). */
export function DriverTab({ personId, profile }: { personId: string; profile: DriverProfile }) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const apiError = useApiError()
  const actions = usePersonActions(personId)
  const [blood, setBlood] = useState(profile.blood_group)
  const [licence, setLicence] = useState(profile.brta_licence_no)
  const [expiry, setExpiry] = useState(profile.brta_licence_expiry ?? '')
  const [training, setTraining] = useState(profile.training_status)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await actions.updateDriver.mutateAsync({
        blood_group: blood,
        brta_licence_no: licence,
        brta_licence_expiry: expiry || null,
        training_status: training,
      })
      toast.success(t('driver.saved'))
    } catch (err) {
      toast.error(apiError(err))
    }
  }

  return (
    <form
      onSubmit={(e) => void submit(e)}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2"
    >
      <p className="m-0 sm:col-span-2">
        {t('driver.number')}:{' '}
        <strong dir="ltr">
          {lang === 'bn' ? toBnDigits(profile.driver_no) : profile.driver_no}
        </strong>
      </p>
      <Field label={t('driver.blood')}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={blood}
            onChange={(e) => setBlood(e.target.value)}
          >
            {BLOOD.map((b) => (
              <option key={b} value={b}>
                {b || '—'}
              </option>
            ))}
          </select>
        )}
      </Field>
      <TextField
        label={t('driver.licence')}
        value={licence}
        onChange={(e) => setLicence(e.target.value)}
      />
      <TextField
        label={t('driver.licenceExpiry')}
        type="date"
        value={expiry}
        onChange={(e) => setExpiry(e.target.value)}
      />
      <Field label={t('driver.training')}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={training}
            onChange={(e) => setTraining(e.target.value)}
          >
            {TRAINING.map((s) => (
              <option key={s} value={s}>
                {t(`training.${s}`)}
              </option>
            ))}
          </select>
        )}
      </Field>
      <Can perm="person.edit">
        <div className="sm:col-span-2">
          <Button type="submit" disabled={actions.updateDriver.isPending}>
            {t('driver.save')}
          </Button>
        </div>
      </Can>
    </form>
  )
}

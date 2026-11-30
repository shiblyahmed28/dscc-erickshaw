import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { AddressFields } from '@/features/geo/address/AddressFields'
import { EMPTY_ADDRESS, type AddressValue } from '@/features/geo/address/address'
import { TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCorrectRegistrationArea } from '../api/applicationApi'
import type { ApplicationRow } from '../types'

/** The owner's registration area (R-D9): shown on the application and the review screen, with a
 * yellow notice when the applicant changed the ward, and a correction form for reviewing
 * officers (audited, needs a reason). The server says whether this officer may correct it now
 * (an open task of the application); the button is shown only then. */
export function RegistrationAreaPanel({
  app,
}: {
  app: ApplicationRow & { can_correct_area?: boolean }
}) {
  const { t } = useTranslation('geo')
  const lang = useLang()
  const apiError = useApiError()
  const correct = useCorrectRegistrationArea(app.id)
  const [editing, setEditing] = useState(false)
  const [address, setAddress] = useState<AddressValue>(EMPTY_ADDRESS)
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const name = pickLang(app as unknown as Record<string, unknown>, 'registration_area_name', lang)
  if (!app.registration_area && !app.can_correct_area) return null

  const save = () => {
    setError(null)
    if (!address.area || !reason.trim()) {
      setError(t('address.problem.area'))
      return
    }
    correct
      .mutateAsync({ area: address.area, ward: address.ward, reason: reason.trim() })
      .then(() => {
        toast.success(t('address.correctDone'))
        setEditing(false)
        setReason('')
      })
      .catch((e: unknown) => setError(apiError(e)))
  }

  return (
    <section
      aria-label={t('address.registrationArea')}
      className="grid gap-2 rounded-xl border border-line bg-surface p-4"
    >
      <h2 className="m-0 text-sm font-semibold">{t('address.registrationArea')}</h2>
      <p className="m-0 flex flex-wrap items-center gap-2">
        <span>{name || '—'}</span>
        {app.registration_ward_number !== null ? (
          <span>
            · {t('address.wardShort', { n: formatNumber(app.registration_ward_number, lang) })}
          </span>
        ) : null}
        {app.registration_ward_overridden ? (
          <StatusChip variant="warning">{t('address.badge')}</StatusChip>
        ) : null}
      </p>
      {app.can_correct_area ? (
        <Can perm="approval.act">
          {editing ? (
            <div className="grid gap-3">
              <AddressFields
                legend={t('address.correct')}
                value={address}
                onChange={setAddress}
                required
              />
              <TextField
                label={t('address.correctReason')}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
              {error ? (
                <p role="alert" className="m-0 text-sm text-bad">
                  {error}
                </p>
              ) : null}
              <div className="flex gap-2">
                <Button className="min-h-11" onClick={save} disabled={correct.isPending}>
                  {t('address.correctSave')}
                </Button>
                <Button variant="outline" className="min-h-11" onClick={() => setEditing(false)}>
                  {t('address.change')}
                </Button>
              </div>
            </div>
          ) : (
            <div>
              <Button variant="outline" className="min-h-11" onClick={() => setEditing(true)}>
                {t('address.correct')}
              </Button>
            </div>
          )}
        </Can>
      ) : null}
    </section>
  )
}

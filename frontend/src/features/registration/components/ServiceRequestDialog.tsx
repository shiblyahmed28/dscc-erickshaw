import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { BATTERY_TYPES } from '@/features/chassis/types'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { PersonPicker } from '@/features/person/components/PersonPicker'
import type { PersonRow } from '@/features/person/types'
import { useVehicleProfile } from '@/features/profiles/api/profileApi'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/shared/components/ui/dialog'
import { FileUpload } from '@/shared/files/FileUpload'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

export type ServiceKind = 'OWNER_CHANGE' | 'VEHICLE_CHANGE' | 'DRIVER_CHANGE'

const OWNER_FIELDS = ['name_bn', 'name_en', 'present_address', 'permanent_address'] as const
const BATTERY_NUMBERS = ['battery_count', 'capacity_ah', 'voltage_v'] as const
const BATTERY_TEXTS = ['brand', 'serial_no'] as const
const SHIFTS = ['DAY', 'NIGHT', 'FULL'] as const

interface Props {
  kind: ServiceKind
  registrationId: string
  vehicleId: string
  onClose: () => void
}

/** Start a service on a registration (counter): owner data, battery or driver change. The fee is
 * invoiced; after payment a DSCC officer verifies and the change is applied. */
export function ServiceRequestDialog({ kind, registrationId, vehicleId, onClose }: Props) {
  const { t } = useTranslation('registration')
  const { t: tf } = useTranslation('fleet')
  const apiError = useApiError()
  const [values, setValues] = useState<Record<string, string>>({})
  const [action, setAction] = useState<'ADD' | 'REMOVE'>('ADD')
  const [shift, setShift] = useState<(typeof SHIFTS)[number]>('DAY')
  const [driver, setDriver] = useState<PersonRow | null>(null)
  const [removing, setRemoving] = useState('')
  const [nidCopy, setNidCopy] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const lang = useLang()
  const profile = useVehicleProfile(kind === 'DRIVER_CHANGE' ? vehicleId : undefined)
  const current = profile.data?.drivers ?? []

  const filled = Object.fromEntries(Object.entries(values).filter(([, v]) => v.trim() !== ''))
  const ready =
    kind === 'DRIVER_CHANGE'
      ? action === 'ADD'
        ? driver !== null
        : removing !== ''
      : Object.keys(filled).length > 0
  const set = (key: string, value: string) => setValues((v) => ({ ...v, [key]: value }))

  const submit = () => {
    setBusy(true)
    setError(null)
    const payload: Record<string, string> =
      kind !== 'DRIVER_CHANGE'
        ? filled
        : action === 'ADD'
          ? { action, driver_person_id: driver?.id ?? '', shift }
          : { action, driver_person_id: removing }
    apiFetch<{ application_no: string }>(
      `/fleet/registrations/${registrationId}/service-requests/`,
      {
        method: 'POST',
        body: { type: kind, payload, files: nidCopy ? { nid_copy: nidCopy } : {} },
      },
    )
      .then((r) => {
        toast.success(t('service.done', { no: r.application_no }))
        onClose()
      })
      .catch((e: unknown) => setError(apiError(e)))
      .finally(() => setBusy(false))
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{t(`service.title.${kind}`)}</DialogTitle>
        </DialogHeader>
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (ready) submit()
          }}
        >
          <p className="m-0 text-sm text-muted">{t(`service.help.${kind}`)}</p>
          {kind === 'OWNER_CHANGE'
            ? OWNER_FIELDS.map((key) => (
                <TextField
                  key={key}
                  label={t(`service.field.${key}`)}
                  value={values[key] ?? ''}
                  onChange={(e) => set(key, e.target.value)}
                />
              ))
            : null}
          {kind === 'VEHICLE_CHANGE' ? (
            <>
              <Field label={tf('battery.type')}>
                {(id) => (
                  <select
                    id={id}
                    className={selectClass}
                    value={values.battery_type ?? ''}
                    onChange={(e) => set('battery_type', e.target.value)}
                  >
                    <option value="">{t('service.unchanged')}</option>
                    {BATTERY_TYPES.map((v) => (
                      <option key={v} value={v}>
                        {tf(`battery.types.${v}`)}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
              {BATTERY_NUMBERS.map((key) => (
                <TextField
                  key={key}
                  label={t(`service.field.${key}`)}
                  inputMode="decimal"
                  dir="ltr"
                  value={values[key] ?? ''}
                  onChange={(e) => set(key, e.target.value)}
                />
              ))}
              {BATTERY_TEXTS.map((key) => (
                <TextField
                  key={key}
                  label={t(`service.field.${key}`)}
                  value={values[key] ?? ''}
                  onChange={(e) => set(key, e.target.value)}
                />
              ))}
            </>
          ) : null}
          {kind === 'DRIVER_CHANGE' ? (
            <>
              <Field label={t('service.action')}>
                {(id) => (
                  <select
                    id={id}
                    className={selectClass}
                    value={action}
                    onChange={(e) => setAction(e.target.value as 'ADD' | 'REMOVE')}
                  >
                    <option value="ADD">{t('service.add')}</option>
                    <option value="REMOVE">{t('service.remove')}</option>
                  </select>
                )}
              </Field>
              {action === 'ADD' ? (
                <>
                  {driver ? (
                    <p className="m-0 flex flex-wrap items-center gap-2">
                      <strong>
                        {pickLang(driver as unknown as Record<string, unknown>, 'name', lang)}
                      </strong>
                      <Button type="button" variant="ghost" onClick={() => setDriver(null)}>
                        {tf('form.ownerChange')}
                      </Button>
                    </p>
                  ) : (
                    <PersonPicker
                      label={t('service.newDriver')}
                      kind="persons"
                      onPick={setDriver}
                      emptyText={t('service.noPerson')}
                    />
                  )}
                  <Field label={tf('assign.shift')}>
                    {(id) => (
                      <select
                        id={id}
                        className={selectClass}
                        value={shift}
                        onChange={(e) => setShift(e.target.value as (typeof SHIFTS)[number])}
                      >
                        {SHIFTS.map((v) => (
                          <option key={v} value={v}>
                            {tf(`shift.${v}`)}
                          </option>
                        ))}
                      </select>
                    )}
                  </Field>
                  <div className="grid gap-1">
                    <span className="text-sm">{t('service.nidCopy')}</span>
                    <FileUpload purpose="APPLICATION_DOC" onUploaded={(f) => setNidCopy(f.id)} />
                  </div>
                </>
              ) : (
                <Field label={t('service.currentDriver')}>
                  {(id) => (
                    <select
                      id={id}
                      className={selectClass}
                      value={removing}
                      onChange={(e) => setRemoving(e.target.value)}
                    >
                      <option value="">{t('service.choose')}</option>
                      {current.map((d) => (
                        <option key={d.assignment_id} value={d.person_id}>
                          {pickLang(d as unknown as Record<string, unknown>, 'name', lang)} ·{' '}
                          {tf(`shift.${d.shift}`)}
                        </option>
                      ))}
                    </select>
                  )}
                </Field>
              )}
            </>
          ) : null}
          {error ? (
            <p role="alert" className="m-0 text-sm text-bad">
              {error}
            </p>
          ) : null}
          <div className="flex gap-2">
            <Button type="submit" className="min-h-11" disabled={!ready || busy}>
              {t('request.send')}
            </Button>
            <Button type="button" variant="outline" className="min-h-11" onClick={onClose}>
              {t('request.cancel')}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

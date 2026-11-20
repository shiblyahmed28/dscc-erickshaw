import { useEffect, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useZones } from '@/features/geo/api/geoApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { Button } from '@/shared/components/ui/button'
import { StatusChip } from '@/shared/components/StatusChip'
import { pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useDuplicates, useModels } from '../api/vehicleApi'
import { fromVehicle } from '../lib/vehicleBody'
import type { ApprovedModel, VehicleBody, VehicleDetail } from '../types'

const EMPTY: VehicleBody = {
  chassis_no: '',
  motor_no: '',
  model: null,
  passenger_capacity: null,
  op_zone: null,
  controller_no: '',
  manufacturer_name_text: '',
  body_colour: '',
  manufacture_year: null,
  insurance_policy_no: '',
  battery_type: '',
  battery_count: null,
}

interface Props {
  /** Counter wizard: the zone is chosen in another step and the model list comes from the wizard. */
  hideZone?: boolean
  models?: ApprovedModel[]
  submitLabel?: string
  mode: 'create' | 'edit'
  initial?: VehicleDetail
  submitting: boolean
  error: string | null
  onSubmit: (body: Partial<VehicleBody>, reason: string) => void
  onCancel: () => void
}

/** Debounced copy of a value: the duplicate check runs once typing pauses. */
function useDebounced<T>(value: T, ms = 400): T {
  const [out, setOut] = useState(value)
  useEffect(() => {
    const id = setTimeout(() => setOut(value), ms)
    return () => clearTimeout(id)
  }, [value, ms])
  return out
}

/** Vehicle fields (Schedule I). Used by "Add e-rickshaw" and "Edit"; the owner is chosen outside. */
export function VehicleForm({
  mode,
  initial,
  submitting,
  error,
  onSubmit,
  onCancel,
  hideZone,
  models: suppliedModels,
  submitLabel,
}: Props) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const base = initial ? fromVehicle(initial) : EMPTY
  const [body, setBody] = useState<VehicleBody>(base)
  const [reason, setReason] = useState('')
  const [missing, setMissing] = useState<Set<string>>(new Set())
  const zones = useZones(!hideZone)
  const fetched = useModels('APPROVED', !suppliedModels)
  const models = suppliedModels ? { data: suppliedModels } : fetched
  const debounced = useDebounced({ c: body.chassis_no, m: body.motor_no })
  const dup = useDuplicates(debounced.c, debounced.m, initial?.id)
  const duplicates = dup.data?.duplicates ?? []
  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)
  const model = models.data?.find((m) => m.id === body.model)
  const serialChanged =
    mode === 'edit' && (body.chassis_no !== base.chassis_no || body.motor_no !== base.motor_no)
  const locked = mode === 'edit' && initial?.status !== 'DRAFT'
  const zone = zones.data?.find((z) => z.id === body.op_zone)

  const set = <K extends keyof VehicleBody>(key: K, value: VehicleBody[K]) =>
    setBody((b) => ({ ...b, [key]: value }))

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const lacking = new Set<string>()
    if (!body.chassis_no.trim()) lacking.add('chassis_no')
    if (!body.motor_no.trim()) lacking.add('motor_no')
    if (!model && !body.passenger_capacity) lacking.add('passenger_capacity')
    if (serialChanged && !reason.trim()) lacking.add('reason')
    setMissing(lacking)
    if (lacking.size > 0) return
    const out: Partial<VehicleBody> = { ...body }
    if (model) out.passenger_capacity = model.passenger_capacity
    if (mode === 'edit') {
      const changed = Object.fromEntries(
        (Object.keys(out) as Array<keyof VehicleBody>)
          .filter((k) => out[k] !== base[k])
          .map((k) => [k, out[k]]),
      ) as Partial<VehicleBody>
      onSubmit(changed, reason.trim())
    } else {
      onSubmit(out, '')
    }
  }

  const req = (k: string) => (missing.has(k) ? t('form.required') : undefined)

  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">{t('form.identity')}</legend>
        <TextField
          label={t('form.chassis')}
          value={body.chassis_no}
          disabled={locked}
          onChange={(e) => set('chassis_no', e.target.value)}
          error={req('chassis_no')}
          dir="ltr"
        />
        <TextField
          label={t('form.motor')}
          value={body.motor_no}
          disabled={locked}
          onChange={(e) => set('motor_no', e.target.value)}
          error={req('motor_no')}
          dir="ltr"
        />
        {locked ? (
          <p className="m-0 text-xs text-muted sm:col-span-2">{t('form.lockedSerial')}</p>
        ) : null}
        {duplicates.length > 0 ? (
          <ul
            className="m-0 grid list-none gap-1 p-0 sm:col-span-2"
            aria-label={t('form.dup.chassis')}
          >
            {duplicates.map((d) => (
              <li
                key={`${d.field}-${d.vehicle_id}`}
                role="alert"
                className="rounded-md border border-warn bg-warn/10 p-2 text-sm"
              >
                <strong>{t(`form.dup.${d.field}`)}</strong>{' '}
                {t('form.dup.detail', {
                  status: t(`vehicles.status.${d.status}`),
                  owner: lang === 'bn' ? d.owner_name_bn : d.owner_name_en || d.owner_name_bn,
                  nid: digits(d.owner_nid_masked),
                })}{' '}
                <Link to={`/vehicles/${d.vehicle_id}`}>{t('form.dup.open')}</Link>
              </li>
            ))}
          </ul>
        ) : null}
        {serialChanged ? (
          <TextField
            label={t('form.reason')}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            error={req('reason')}
            className="sm:col-span-2"
          />
        ) : null}
        <TextField
          label={t('form.controller')}
          value={body.controller_no}
          onChange={(e) => set('controller_no', e.target.value)}
          dir="ltr"
        />
      </fieldset>

      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">{t('form.specs')}</legend>
        <Field label={t('form.model')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={body.model ?? ''}
              onChange={(e) => {
                const picked = models.data?.find((m) => m.id === e.target.value)
                setBody((b) => ({
                  ...b,
                  model: e.target.value || null,
                  passenger_capacity: picked ? picked.passenger_capacity : b.passenger_capacity,
                  manufacturer_name_text:
                    picked && !b.manufacturer_name_text
                      ? picked.manufacturer_name_en
                      : b.manufacturer_name_text,
                }))
              }}
            >
              <option value="">{t('form.noModel')}</option>
              {(models.data ?? []).map((m) => (
                <option key={m.id} value={m.id}>
                  {pickLang(m as unknown as Record<string, unknown>, 'manufacturer_name', lang)} ·{' '}
                  {m.model_name}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('form.manufacturer')}
          value={body.manufacturer_name_text}
          onChange={(e) => set('manufacturer_name_text', e.target.value)}
        />
        <Field
          label={t('form.capacity')}
          error={req('passenger_capacity')}
          hint={model ? t('form.capacityFromModel') : undefined}
        >
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={model ? model.passenger_capacity : (body.passenger_capacity ?? '')}
              disabled={Boolean(model)}
              onChange={(e) =>
                set('passenger_capacity', e.target.value ? Number(e.target.value) : null)
              }
            >
              <option value="">—</option>
              <option value="2">{digits('2')}</option>
              <option value="4">{digits('4')}</option>
            </select>
          )}
        </Field>
        {hideZone ? null : (
          <Field label={t('form.zone')}>
            {(id) => (
              <span className="flex items-center gap-2">
                {zone ? (
                  <span
                    aria-hidden
                    className="size-5 shrink-0 rounded-full border border-line"
                    style={{ backgroundColor: zone.colour_hex }}
                  />
                ) : null}
                <select
                  id={id}
                  className={selectClass}
                  value={body.op_zone ?? ''}
                  onChange={(e) => set('op_zone', e.target.value || null)}
                >
                  <option value="">{t('form.noZone')}</option>
                  {(zones.data ?? []).map((z) => (
                    <option key={z.id} value={z.id}>
                      {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                    </option>
                  ))}
                </select>
              </span>
            )}
          </Field>
        )}
        <TextField
          label={t('form.colour')}
          value={body.body_colour}
          onChange={(e) => set('body_colour', e.target.value)}
        />
        <TextField
          label={t('form.year')}
          type="number"
          value={body.manufacture_year ?? ''}
          onChange={(e) =>
            set('manufacture_year', e.target.value === '' ? null : Number(e.target.value))
          }
        />
        <TextField
          label={t('form.insurance')}
          value={body.insurance_policy_no}
          onChange={(e) => set('insurance_policy_no', e.target.value)}
        />
        <TextField
          label={t('form.batteryType')}
          value={body.battery_type}
          onChange={(e) => set('battery_type', e.target.value)}
        />
        <TextField
          label={t('form.batteryCount')}
          type="number"
          min={0}
          value={body.battery_count ?? ''}
          onChange={(e) =>
            set('battery_count', e.target.value === '' ? null : Number(e.target.value))
          }
        />
      </fieldset>

      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      <div className="flex gap-2">
        <Button type="submit" disabled={submitting}>
          {submitting ? t('form.saving') : (submitLabel ?? t('form.save'))}
        </Button>
        <Button type="button" variant="outline" onClick={onCancel}>
          {t('form.cancel')}
        </Button>
        {initial ? (
          <StatusChip variant="neutral">{t(`vehicles.status.${initial.status}`)}</StatusChip>
        ) : null}
      </div>
    </form>
  )
}

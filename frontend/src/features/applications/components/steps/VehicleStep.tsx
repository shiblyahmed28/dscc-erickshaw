import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { PHOTO_VIEWS, type PhotoView } from '@/features/vehicles/types'
import { type ManualChassis, useWizardVehicles } from '../../api/applicationApi'
import { ChassisPicker } from './ChassisPicker'
import { StepMessages } from '../Messages'
import type { StepProps } from '../StepContext'
import { useWizardMode, WIZARD_PATHS } from '../WizardMode'

/** The battery the applicant declares (Form-1): serial number and capacity in Ah. The inspection
 * compares it with the manufacturer's record. */
function BatteryFields({
  value,
  saving,
  onChange,
}: {
  value: Record<string, unknown>
  saving: boolean
  onChange: StepProps['onChange']
}) {
  const { t } = useTranslation('applications')
  const saved = (value.applicant_battery as { serial_no?: string; capacity_ah?: string }) ?? {}
  const [serial, setSerial] = useState(saved.serial_no ?? '')
  const [capacity, setCapacity] = useState(saved.capacity_ah ?? '')
  const dirty = serial !== (saved.serial_no ?? '') || capacity !== (saved.capacity_ah ?? '')
  return (
    <div className="grid gap-2 rounded-xl border border-line bg-surface p-3">
      <h3 className="m-0 text-sm font-semibold">{t('vehicle.battery.title')}</h3>
      <p className="m-0 text-xs text-muted">{t('vehicle.battery.hint')}</p>
      <div className="grid gap-2 sm:grid-cols-2">
        <TextField
          label={t('vehicle.battery.serial')}
          value={serial}
          onChange={(e) => setSerial(e.target.value)}
          dir="ltr"
        />
        <TextField
          label={t('vehicle.battery.capacity')}
          inputMode="decimal"
          value={capacity}
          onChange={(e) => setCapacity(e.target.value)}
          dir="ltr"
        />
      </div>
      <div>
        <Button
          size="sm"
          variant="outline"
          disabled={saving || !dirty}
          onClick={() =>
            onChange(
              { ...value, applicant_battery: { serial_no: serial, capacity_ah: capacity } },
              { save: true },
            )
          }
        >
          {t('vehicle.battery.save')}
        </Button>
      </div>
    </div>
  )
}

function Photos({
  photos,
  onChange,
}: {
  photos: Record<string, string>
  onChange: (next: Record<string, string>) => void
}) {
  const { t } = useTranslation('fleet')
  const endpoint = WIZARD_PATHS[useWizardMode()].upload
  return (
    <ul className="m-0 grid list-none gap-2 p-0 sm:grid-cols-3">
      {PHOTO_VIEWS.map((view: PhotoView) => (
        <li
          key={view}
          className="grid gap-1 rounded-lg border border-line bg-surface p-2"
          data-testid={`vphoto-${view}`}
        >
          <span className="text-xs font-semibold">
            {t(`photo.${view}`)} {photos[view] ? '✓' : ''}
          </span>
          <FileUpload
            purpose="VEHICLE_PHOTO"
            endpoint={endpoint}
            onUploaded={(f) => onChange({ ...photos, [view]: f.id })}
          />
        </li>
      ))}
    </ul>
  )
}

interface ChassisInfo {
  manufacturer_name_bn: string
  manufacturer_name_en: string
  model: string
  chassis_no: string
  motor_no: string
  manufacture_year: number | null
  colour: string
  seat_capacity: number
  passenger_capacity: number
  body_type: string
  length_mm: number | null
  width_mm: number | null
  height_mm: number | null
  battery: {
    type: string
    count: number
    capacity_ah: string | null
    voltage_v: string | null
    brand: string
  } | null
}

/** Everything the chassis record says, read only (filled in when the chassis is picked). */
function ChassisDetails({ info }: { info: ChassisInfo | undefined }) {
  const { t } = useTranslation('applications')
  const { t: tf } = useTranslation('fleet')
  const lang = useLang()
  if (!info) return null
  const n = (v: string | number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))
  const size = [info.length_mm, info.width_mm, info.height_mm]
  const rows: [string, string][] = [
    [
      'manufacturer',
      (lang === 'bn' ? info.manufacturer_name_bn : info.manufacturer_name_en) ||
        info.manufacturer_name_en,
    ],
    ['model', info.model],
    ['chassisNo', info.chassis_no],
    ['motorNo', info.motor_no],
    ['year', info.manufacture_year ? n(info.manufacture_year).replace(/,/g, '') : ''],
    ['colour', info.colour],
    ['passengers', n(info.passenger_capacity)],
    ['bodyType', info.body_type],
    ['size', size.every((v) => v) ? size.map((v) => n(v as number)).join(' × ') : ''],
    [
      'battery',
      info.battery
        ? [
            tf(`battery.types.${info.battery.type}`, { defaultValue: info.battery.type }),
            info.battery.count > 1 ? `× ${n(info.battery.count)}` : '',
            info.battery.capacity_ah ? `${n(info.battery.capacity_ah)} Ah` : '',
            info.battery.voltage_v ? `${n(info.battery.voltage_v)} V` : '',
            info.battery.brand,
          ]
            .filter(Boolean)
            .join(' ')
        : '',
    ],
  ]
  return (
    <section aria-label={t('vehicle.chassis.details')} data-testid="chassis-details">
      <h3 className="m-0 mb-1 text-sm font-semibold">{t('vehicle.chassis.details')}</h3>
      <dl className="m-0 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
        {rows
          .filter(([, v]) => v)
          .map(([k, v]) => (
            <div key={k} className="flex justify-between gap-2">
              <dt className="text-muted">{t(`vehicle.chassis.info.${k}`)}</dt>
              <dd className="m-0 font-medium" dir={k.endsWith('No') ? 'ltr' : undefined}>
                {v}
              </dd>
            </div>
          ))}
      </dl>
    </section>
  )
}

/** Vehicle: an existing one found by chassis number, or a new one picked from the approved chassis
 * master (never typed in, X2.2), then its photos and the applicant's battery. */
/** A saved hand-typed chassis as the form's own values (the server keeps the year as a number). */
function typedValues(saved: unknown): ManualChassis | undefined {
  if (!saved || typeof saved !== 'object') return undefined
  return Object.fromEntries(
    Object.entries(saved).map(([k, v]) => [k, v === null ? '' : String(v)]),
  ) as unknown as ManualChassis
}

export function VehicleStep({ draft, value, info, saving, onChange }: StepProps) {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const [chassis, setChassis] = useState('')
  const citizen = useWizardMode() === 'citizen'
  const [extras, setExtras] = useState<Record<string, string>>({})
  const [typed, setTyped] = useState<ManualChassis | undefined>()
  const [notes, setNotes] = useState(String(value.condition_notes ?? ''))
  const found = useWizardVehicles(chassis)
  const digits = (v: string | number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))
  const regularise = draft.type === 'REGULARISE'
  const summary = value.summary as
    { chassis_no: string; motor_no: string; capacity: number } | undefined
  const duplicates = (value.duplicate_vehicle_ids as string[] | undefined) ?? []
  const fromMaster = !!value.chassis_master_id
  const typedChassis = value.chassis_source === 'MANUAL' // X16: not in the master
  const editable = value.fields_editable === true
  const edits = (value.edits as { field: string }[] | undefined) ?? []

  if (summary && value.mode) {
    return (
      <div className="grid gap-3">
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3">
          <span className="font-semibold" dir="ltr">
            {summary.chassis_no}
          </span>
          <span className="font-mono text-xs text-muted" dir="ltr">
            {summary.motor_no}
          </span>
          <span className="text-xs">{digits(summary.capacity)}</span>
          <span className="text-xs text-muted">
            {value.mode === 'existing'
              ? t('vehicle.existingBadge')
              : typedChassis
                ? t('vehicle.manual.badge')
                : t('vehicle.chassis.fromMaster')}
          </span>
          <Button
            variant="ghost"
            size="sm"
            className="ms-auto"
            onClick={() => {
              setTyped(typedValues(value.manual))
              onChange({}, { save: true })
            }}
          >
            {t('vehicle.change')}
          </Button>
        </div>
        {duplicates.length > 0 ? (
          <p className="m-0 text-sm text-muted">{t('vehicle.dupNote')}</p>
        ) : null}
        {value.mode === 'new' ? (
          <BatteryFields
            value={value as Record<string, unknown>}
            saving={saving}
            onChange={onChange}
          />
        ) : null}
        {fromMaster || typedChassis ? (
          <div className="grid gap-2 rounded-xl border border-line bg-surface p-3">
            {typedChassis ? (
              <p role="alert" className="m-0 text-sm text-bad" data-testid="manual-chassis-note">
                {t('vehicle.manual.flagNote')}
              </p>
            ) : (
              <>
                <ChassisDetails info={value.chassis_info as ChassisInfo | undefined} />
                <p className="m-0 text-sm text-muted">{t('vehicle.chassis.lockedNote')}</p>
              </>
            )}
            {edits.length > 0 ? (
              <p role="status" className="m-0 text-sm text-warn">
                {t('vehicle.chassis.edited', { fields: edits.map((e) => e.field).join(', ') })}
              </p>
            ) : null}
            <div className="grid gap-2 sm:grid-cols-2">
              {(
                [
                  ['controller_no', 'vehicle.chassis.controller'],
                  ['insurance_policy_no', 'vehicle.chassis.insurance'],
                  ...(editable
                    ? ([
                        ['body_colour', 'vehicle.chassis.colour'],
                        ['manufacture_year', 'vehicle.chassis.year'],
                      ] as const)
                    : []),
                ] as const
              ).map(([key, label]) => (
                <TextField
                  key={key}
                  label={t(label)}
                  value={
                    extras[key] ??
                    String(((value.vehicle as Record<string, unknown>) ?? {})[key] ?? '')
                  }
                  onChange={(e) => setExtras({ ...extras, [key]: e.target.value })}
                />
              ))}
            </div>
            <h3 className="m-0 text-sm font-semibold">{t('vehicle.photos')}</h3>
            <Photos
              photos={(value.photos as Record<string, string> | undefined) ?? {}}
              onChange={(next) => onChange({ ...value, photos: next }, { save: true })}
            />
            <div>
              <Button
                size="sm"
                variant="outline"
                disabled={saving || Object.keys(extras).length === 0}
                onClick={() =>
                  onChange(
                    {
                      ...value,
                      vehicle: { ...((value.vehicle as Record<string, unknown>) ?? {}), ...extras },
                    },
                    { save: true },
                  )
                }
              >
                {t('vehicle.chassis.saveDetails')}
              </Button>
            </div>
          </div>
        ) : null}
        {regularise ? (
          <TextField
            label={t('vehicle.notes')}
            value={notes}
            onChange={(e) => {
              setNotes(e.target.value)
              onChange({ ...value, condition_notes: e.target.value })
            }}
          />
        ) : null}
        {info?.saved ? <StepMessages errors={info.errors} warnings={info.warnings} /> : null}
      </div>
    )
  }

  return (
    <div className="grid gap-4">
      {citizen ? null : (
        <section
          className="grid gap-2 rounded-xl border border-line bg-surface p-4"
          aria-label={t('vehicle.findExisting')}
        >
          <TextField
            label={t('vehicle.search')}
            value={chassis}
            autoComplete="off"
            onChange={(e) => setChassis(e.target.value)}
            dir="ltr"
          />
          {chassis.trim().length >= 3 ? (
            (found.data ?? []).length > 0 ? (
              <ul className="m-0 grid list-none gap-1 p-0">
                {(found.data ?? []).map((v) => (
                  <li
                    key={v.id}
                    className="flex flex-wrap items-center gap-2 rounded-md border border-line p-2"
                  >
                    <strong dir="ltr">{v.chassis_no}</strong>
                    <span className="text-xs text-muted">
                      {lang === 'bn' ? v.owner_name_bn : v.owner_name_en || v.owner_name_bn} ·{' '}
                      <span dir="ltr">{digits(v.owner_nid)}</span>
                    </span>
                    <Button
                      size="sm"
                      className="ms-auto"
                      disabled={saving}
                      onClick={() =>
                        onChange(
                          { mode: 'existing', vehicle_id: v.id, condition_notes: notes },
                          { save: true },
                        )
                      }
                    >
                      {t('vehicle.useThis')}
                    </Button>
                  </li>
                ))}
              </ul>
            ) : found.isFetching ? null : (
              <p className="m-0 text-sm text-muted">{t('vehicle.none')}</p>
            )
          ) : null}
        </section>
      )}

      <ChassisPicker
        applicationId={draft.id}
        typed={typed}
        saving={saving}
        onManual={(manual) =>
          onChange(
            {
              mode: 'new',
              manual,
              vehicle: {},
              photos: {},
              condition_notes: regularise ? notes : '',
            },
            { save: true },
          )
        }
        onPick={(pick) => {
          onChange(
            {
              mode: 'new',
              chassis_master_id: pick.id,
              ...(pick.claimToken ? { claim_token: pick.claimToken } : {}),
              vehicle: {},
              photos: {},
              condition_notes: regularise ? notes : '',
            },
            { save: true },
          )
        }}
      />
      {info?.saved ? <StepMessages errors={info.errors} warnings={info.warnings} /> : null}
    </div>
  )
}

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { VehicleForm } from '@/features/vehicles/components/VehicleForm'
import { PHOTO_VIEWS, type PhotoView } from '@/features/vehicles/types'
import { useWizardModels, useWizardVehicles } from '../../api/applicationApi'
import { ChassisPicker } from './ChassisPicker'
import { StepMessages } from '../Messages'
import type { StepProps } from '../StepContext'
import { useWizardMode, WIZARD_PATHS } from '../WizardMode'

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

/** Vehicle: an existing one found by chassis number, or the details of a new one (with photos). */
export function VehicleStep({ draft, value, info, saving, onChange }: StepProps) {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const models = useWizardModels()
  const [chassis, setChassis] = useState('')
  const citizen = useWizardMode() === 'citizen'
  const [creating, setCreating] = useState(false) // the chassis list comes first; manual is the fallback
  const [extras, setExtras] = useState<Record<string, string>>({})
  const [photos, setPhotos] = useState<Record<string, string>>({})
  const [notes, setNotes] = useState(String(value.condition_notes ?? ''))
  const found = useWizardVehicles(chassis)
  const digits = (v: string | number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))
  const regularise = draft.type === 'REGULARISE'
  const summary = value.summary as
    { chassis_no: string; motor_no: string; capacity: number } | undefined
  const duplicates = (value.duplicate_vehicle_ids as string[] | undefined) ?? []
  const fromMaster = !!value.chassis_master_id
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
              : fromMaster
                ? t('vehicle.chassis.fromMaster')
                : t('vehicle.chassis.manualBadge')}
          </span>
          <Button
            variant="ghost"
            size="sm"
            className="ms-auto"
            onClick={() => onChange({}, { save: true })}
          >
            {t('vehicle.change')}
          </Button>
        </div>
        {duplicates.length > 0 ? (
          <p className="m-0 text-sm text-muted">{t('vehicle.dupNote')}</p>
        ) : null}
        {fromMaster ? (
          <div className="grid gap-2 rounded-xl border border-line bg-surface p-3">
            <p className="m-0 text-sm text-muted">{t('vehicle.chassis.lockedNote')}</p>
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
                      <span dir="ltr">{digits(v.owner_nid_masked)}</span>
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

      {!creating ? (
        <ChassisPicker
          applicationId={draft.id}
          saving={saving}
          onManual={() => setCreating(true)}
          onPick={(match) => {
            onChange(
              {
                mode: 'new',
                chassis_master_id: match.id,
                vehicle: {},
                photos,
                condition_notes: regularise ? notes : '',
              },
              { save: true },
            )
          }}
        />
      ) : null}
      {creating ? (
        <section className="grid gap-3" aria-label={t('vehicle.newVehicle')}>
          <h3 className="m-0 text-sm font-semibold">{t('vehicle.photos')}</h3>
          <Photos photos={photos} onChange={setPhotos} />
          {regularise ? (
            <TextField
              label={t('vehicle.notes')}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          ) : null}
          <VehicleForm
            mode="create"
            hideZone
            models={models.data ?? []}
            submitLabel={t('vehicle.useDetails')}
            submitting={saving}
            error={null}
            onCancel={() => setCreating(false)}
            onSubmit={(body) =>
              onChange(
                { mode: 'new', vehicle: body, photos, condition_notes: regularise ? notes : '' },
                { save: true },
              )
            }
          />
        </section>
      ) : null}
      {info?.saved ? <StepMessages errors={info.errors} warnings={info.warnings} /> : null}
    </div>
  )
}

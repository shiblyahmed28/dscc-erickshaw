import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { BatteryFields } from '@/features/chassis/components/BatteryFields'
import { type Battery, batteryForm } from '@/features/chassis/types'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { usePortalMe } from '../api/portalApi'
import { uploadFile } from '@/shared/files/upload'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import {
  type ChassisInput,
  type PortalChassis,
  usePortalModels,
  useSaveChassis,
} from '../api/portalApi'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

const text = (v: string | number | null | undefined) =>
  v === null || v === undefined ? '' : String(v)

/**
 * Add a chassis (or fix a draft) with every detail DSCC needs. A new one needs its part serials
 * and the chassis plate photo at once (X5.4); the other photos come after saving.
 */
export function ChassisDialog({
  chassis,
  onClose,
}: {
  chassis?: PortalChassis
  onClose: () => void
}) {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const apiError = useApiError()
  const models = usePortalModels()
  const save = useSaveChassis(chassis?.id)
  const [f, setF] = useState<ChassisInput>({
    chassis_no: chassis?.chassis_no ?? '',
    motor_no: chassis?.motor_no ?? '',
    model: chassis?.model ?? '',
    manufacture_year: text(chassis?.manufacture_year),
    colour: chassis?.colour ?? '',
    body_type: chassis?.body_type ?? '',
    length_mm: text(chassis?.length_mm),
    width_mm: text(chassis?.width_mm),
    height_mm: text(chassis?.height_mm),
    controller_no: chassis?.controller_no ?? '',
    speed_limiter_kmh: text(chassis?.speed_limiter_kmh),
    horn_db: text(chassis?.horn_db),
    speedometer_fitted: chassis?.speedometer_fitted ?? false,
    speedometer_no: chassis?.speedometer_no ?? '',
  })
  const [plate, setPlate] = useState<File | null>(null)
  const [battery, setBattery] = useState(batteryForm((chassis?.battery as Battery | null) ?? null))
  const [message, setMessage] = useState<string | null>(null)
  const componentsRequired = usePortalMe().data?.components_required !== false
  const set = (patch: Partial<ChassisInput>) => setF({ ...f, ...patch })

  const submit = async () => {
    setMessage(null)
    try {
      const platePhoto = plate
        ? (await uploadFile({ file: plate, purpose: 'VEHICLE_PHOTO' })).id
        : undefined
      await save.mutateAsync({ form: f, battery, ...(platePhoto ? { platePhoto } : {}) })
      toast.success(t('chassis.saved'))
      onClose()
    } catch (e) {
      setMessage(apiError(e))
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{chassis ? t('chassis.edit') : t('chassis.add')}</DialogTitle>
          <DialogDescription className="sr-only">{t('chassis.add')}</DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={t('chassis.chassisNo')}
            value={f.chassis_no}
            onChange={(e) => set({ chassis_no: e.target.value })}
          />
          <TextField
            label={t('chassis.motorNo')}
            value={f.motor_no}
            onChange={(e) => set({ motor_no: e.target.value })}
          />
          <Field label={t('chassis.model')} hint={t('chassis.modelHint')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={f.model}
                onChange={(e) => set({ model: e.target.value })}
              >
                <option value="">—</option>
                {(models.data ?? []).map((m) => (
                  <option key={m.id} value={m.model_name}>
                    {m.model_name} ({formatNumber(m.seats, lang)})
                  </option>
                ))}
              </select>
            )}
          </Field>
          <TextField
            label={t('chassis.year')}
            inputMode="numeric"
            value={f.manufacture_year}
            onChange={(e) => set({ manufacture_year: e.target.value })}
          />
          <TextField
            label={t('chassis.colour')}
            value={f.colour}
            onChange={(e) => set({ colour: e.target.value })}
          />
          <TextField
            label={t('chassis.bodyType')}
            value={f.body_type}
            onChange={(e) => set({ body_type: e.target.value })}
          />
          <TextField
            label={t('chassis.length')}
            inputMode="numeric"
            value={f.length_mm}
            onChange={(e) => set({ length_mm: e.target.value })}
          />
          <TextField
            label={t('chassis.width')}
            inputMode="numeric"
            value={f.width_mm}
            onChange={(e) => set({ width_mm: e.target.value })}
          />
          <TextField
            label={t('chassis.height')}
            inputMode="numeric"
            value={f.height_mm}
            onChange={(e) => set({ height_mm: e.target.value })}
          />
          <TextField
            label={t('chassis.controllerNo')}
            value={f.controller_no}
            onChange={(e) => set({ controller_no: e.target.value })}
          />
          <TextField
            label={t('chassis.speedometerNo')}
            value={f.speedometer_no}
            onChange={(e) => set({ speedometer_no: e.target.value })}
          />
          <TextField
            label={t('chassis.speedLimiter')}
            inputMode="decimal"
            value={f.speed_limiter_kmh}
            onChange={(e) => set({ speed_limiter_kmh: e.target.value })}
          />
          <TextField
            label={t('chassis.horn')}
            inputMode="decimal"
            value={f.horn_db}
            onChange={(e) => set({ horn_db: e.target.value })}
          />
          <label className="flex min-h-11 items-center gap-2 sm:col-span-2">
            <input
              type="checkbox"
              checked={f.speedometer_fitted}
              onChange={(e) => set({ speedometer_fitted: e.target.checked })}
            />
            {t('chassis.speedometer')}
          </label>
        </div>
        <h3 className="m-0 text-base">{t('chassis.battery')}</h3>
        <BatteryFields value={battery} onChange={setBattery} />
        {chassis ? null : (
          <Field label={t('chassis.platePhoto')} hint={t('chassis.componentsHint')}>
            {(id) => (
              <input
                id={id}
                type="file"
                accept="image/jpeg,image/png"
                className="min-h-11"
                onChange={(e) => setPlate(e.target.files?.[0] ?? null)}
              />
            )}
          </Field>
        )}
        {message ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {message}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="outline" className="min-h-11" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button
            className="min-h-11"
            disabled={
              !f.chassis_no.trim() ||
              !f.motor_no.trim() ||
              !f.model ||
              (componentsRequired &&
                (!f.controller_no.trim() ||
                  !f.speedometer_no.trim() ||
                  !battery.serial_no.trim() ||
                  (!chassis && !plate))) ||
              save.isPending
            }
            onClick={() => void submit()}
          >
            {t('save')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

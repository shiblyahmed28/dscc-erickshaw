import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useManufacturers } from '@/features/vehicles/api/vehicleApi'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useSaveChassis } from '../api/chassisApi'
import { batteryBody, batteryForm, isBatteryBlank, type Chassis } from '../types'
import { BatteryFields } from './BatteryFields'

const text = (v: string | number | null | undefined) =>
  v === null || v === undefined ? '' : String(v)

/** Add a chassis record, or edit one (a reserved or used record only takes remarks). */
export function ChassisFormDialog({
  chassis,
  onClose,
}: {
  chassis?: Chassis
  onClose: (saved?: Chassis) => void
}) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const makers = useManufacturers()
  const save = useSaveChassis(chassis?.id)
  const locked = chassis?.locked ?? false
  const [f, setF] = useState({
    manufacturer: chassis?.manufacturer ?? '',
    chassis_no: chassis?.chassis_no_raw || chassis?.chassis_no || '',
    motor_no: chassis?.motor_no_raw || chassis?.motor_no || '',
    model: chassis?.model ?? '',
    manufacture_year: text(chassis?.manufacture_year),
    colour: chassis?.colour ?? '',
    seat_capacity: text(chassis?.seat_capacity),
    body_type: chassis?.body_type ?? '',
    length_mm: text(chassis?.length_mm),
    width_mm: text(chassis?.width_mm),
    height_mm: text(chassis?.height_mm),
    remarks: chassis?.remarks ?? '',
  })
  const [battery, setBattery] = useState(batteryForm(chassis?.battery ?? null))
  const [message, setMessage] = useState<string | null>(null)
  const set = (patch: Partial<typeof f>) => setF({ ...f, ...patch })
  const num = (v: string) => (v.trim() === '' ? null : Number(v))

  const submit = async () => {
    setMessage(null)
    const body: Record<string, unknown> = locked
      ? { remarks: f.remarks }
      : {
          ...f,
          manufacture_year: num(f.manufacture_year),
          length_mm: num(f.length_mm),
          width_mm: num(f.width_mm),
          height_mm: num(f.height_mm),
          battery: !chassis && isBatteryBlank(battery) ? null : batteryBody(battery),
        }
    if (!locked && f.seat_capacity.trim() === '') delete body.seat_capacity
    else if (!locked) body.seat_capacity = Number(f.seat_capacity)
    try {
      const saved = await save.mutateAsync(body)
      toast.success(t('chassis.saved'))
      onClose(saved)
    } catch (e) {
      // name the refused fields, not only "the data is invalid" (B-050)
      const labels: Record<string, string> = {
        manufacturer: 'manufacturer',
        chassis_no: 'chassisNo',
        motor_no: 'motorNo',
        model: 'model',
        manufacture_year: 'year',
        colour: 'colour',
        seat_capacity: 'seats',
        body_type: 'bodyType',
        length_mm: 'length',
        width_mm: 'width',
        height_mm: 'height',
        remarks: 'remarks',
      }
      const fields = Object.entries((isApiError(e) && e.errors) || {}).map(
        ([name, value]) =>
          `${labels[name] ? t(`chassis.${labels[name]}`) : name}: ${[value]
            .flat()
            .filter((v) => typeof v === 'string')
            .join(' ')}`,
      )
      setMessage([apiError(e), ...fields].join(' · '))
    }
  }

  const missing = !locked && (!f.manufacturer || !f.chassis_no.trim() || !f.motor_no.trim())

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{chassis ? t('chassis.edit') : t('chassis.add')}</DialogTitle>
          <DialogDescription>
            {locked ? t('chassis.lockedHint') : t('chassis.formHint')}
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={`${t('chassis.manufacturer')} *`}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                disabled={locked}
                value={f.manufacturer}
                onChange={(e) => set({ manufacturer: e.target.value })}
              >
                <option value="">—</option>
                {(makers.data ?? [])
                  .filter((m) => m.is_active || m.id === f.manufacturer)
                  .map((m) => (
                    <option key={m.id} value={m.id}>
                      {pickLang(m as unknown as Record<string, unknown>, 'name', lang)}
                    </option>
                  ))}
              </select>
            )}
          </Field>
          <TextField
            label={t('chassis.model')}
            disabled={locked}
            value={f.model}
            onChange={(e) => set({ model: e.target.value })}
          />
          <TextField
            label={`${t('chassis.chassisNo')} *`}
            dir="ltr"
            disabled={locked}
            value={f.chassis_no}
            onChange={(e) => set({ chassis_no: e.target.value })}
          />
          <TextField
            label={`${t('chassis.motorNo')} *`}
            dir="ltr"
            disabled={locked}
            value={f.motor_no}
            onChange={(e) => set({ motor_no: e.target.value })}
          />
          <TextField
            label={t('chassis.year')}
            type="number"
            disabled={locked}
            value={f.manufacture_year}
            onChange={(e) => set({ manufacture_year: e.target.value })}
          />
          <TextField
            label={t('chassis.colour')}
            disabled={locked}
            value={f.colour}
            onChange={(e) => set({ colour: e.target.value })}
          />
          <TextField
            label={t('chassis.seats')}
            type="number"
            min={1}
            max={12}
            hint={t('chassis.seatsHint')}
            disabled={locked}
            value={f.seat_capacity}
            onChange={(e) => set({ seat_capacity: e.target.value })}
          />
          <TextField
            label={t('chassis.bodyType')}
            disabled={locked}
            value={f.body_type}
            onChange={(e) => set({ body_type: e.target.value })}
          />
          <TextField
            label={t('chassis.length')}
            type="number"
            disabled={locked}
            value={f.length_mm}
            onChange={(e) => set({ length_mm: e.target.value })}
          />
          <TextField
            label={t('chassis.width')}
            type="number"
            disabled={locked}
            value={f.width_mm}
            onChange={(e) => set({ width_mm: e.target.value })}
          />
          <TextField
            label={t('chassis.height')}
            type="number"
            disabled={locked}
            value={f.height_mm}
            onChange={(e) => set({ height_mm: e.target.value })}
          />
          <TextField
            label={t('chassis.remarks')}
            value={f.remarks}
            onChange={(e) => set({ remarks: e.target.value })}
          />
        </div>
        <section className="grid gap-2">
          <h3 className="m-0 text-sm font-semibold">{t('chassis.initialBattery')}</h3>
          <BatteryFields value={battery} onChange={setBattery} disabled={locked} />
        </section>
        {missing ? (
          <p role="status" className="m-0 text-sm text-muted">
            {t('chassis.requiredHint')}
          </p>
        ) : null}
        {message ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {message}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="outline" onClick={() => onClose()}>
            {t('masters.cancel')}
          </Button>
          <Button disabled={save.isPending || missing} onClick={() => void submit()}>
            {t('masters.save')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

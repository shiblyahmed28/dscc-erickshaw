import { useId, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { TextField } from '@/features/iam/components/fields'
import { Button } from '@/shared/components/ui/button'
import type { ManualChassis } from '../../api/applicationApi'

const EMPTY: ManualChassis = {
  chassis_no: '',
  motor_no: '',
  manufacturer_name_text: '',
  model_name_text: '',
  body_colour: '',
  manufacture_year: '',
  passenger_capacity: '4',
}

/** X16 (CHASSIS_ALLOW_UNKNOWN): "Chassis not in the system? Enter it yourself." The applicant (or
 * the counter operator) types the numbers and the facts of a chassis the master does not have.
 * The application goes on with a red flag and the approver decides at the end. */
export function ManualChassisForm({
  initialNumber,
  makers = [],
  typed,
  saving,
  onSubmit,
}: {
  initialNumber: string
  /** Names the system knows, offered while typing; any other name may be typed. */
  makers?: string[]
  /** what was typed before "change" was pressed: a wrong year costs one field, not seven */
  typed?: ManualChassis
  saving: boolean
  onSubmit: (value: ManualChassis) => void
}) {
  const { t } = useTranslation('applications')
  const [open, setOpen] = useState(typed !== undefined)
  const makerList = useId()
  const [v, setV] = useState<ManualChassis>({
    ...(typed ?? EMPTY),
    chassis_no: initialNumber,
  })
  const set = (k: keyof ManualChassis) => (e: { target: { value: string } }) =>
    setV({ ...v, [k]: e.target.value })
  const complete = Object.values(v).every((x) => x.trim().length > 0)
  if (!open) {
    return (
      <div className="grid gap-1" data-testid="manual-chassis-offer">
        <p className="m-0 text-sm text-muted">{t('vehicle.manual.offer')}</p>
        <div>
          <Button size="sm" variant="outline" onClick={() => setOpen(true)}>
            {t('vehicle.manual.open')}
          </Button>
        </div>
      </div>
    )
  }
  return (
    <section
      className="grid gap-2 rounded-md border border-bad p-3"
      aria-label={t('vehicle.manual.title')}
      data-testid="manual-chassis-form"
    >
      <h4 className="m-0 text-sm font-semibold">{t('vehicle.manual.title')}</h4>
      <p className="m-0 text-xs text-muted">{t('vehicle.manual.hint')}</p>
      <div className="grid gap-2 sm:grid-cols-2">
        <TextField
          label={t('vehicle.manual.chassisNo')}
          value={v.chassis_no}
          dir="ltr"
          onChange={set('chassis_no')}
        />
        <TextField
          label={t('vehicle.manual.motorNo')}
          value={v.motor_no}
          dir="ltr"
          onChange={set('motor_no')}
        />
        <TextField
          label={t('vehicle.manual.maker')}
          value={v.manufacturer_name_text}
          list={makerList}
          autoComplete="off"
          onChange={set('manufacturer_name_text')}
        />
        <TextField
          label={t('vehicle.manual.model')}
          value={v.model_name_text}
          onChange={set('model_name_text')}
        />
        <TextField
          label={t('vehicle.manual.colour')}
          value={v.body_colour}
          onChange={set('body_colour')}
        />
        <TextField
          label={t('vehicle.manual.year')}
          inputMode="numeric"
          value={v.manufacture_year}
          dir="ltr"
          onChange={set('manufacture_year')}
        />
        <TextField
          label={t('vehicle.manual.seats')}
          inputMode="numeric"
          value={v.passenger_capacity}
          dir="ltr"
          onChange={set('passenger_capacity')}
        />
      </div>
      <datalist id={makerList}>
        {makers.map((name) => (
          <option key={name} value={name} />
        ))}
      </datalist>
      <div>
        <Button size="sm" disabled={saving || !complete} onClick={() => onSubmit(v)}>
          {t('vehicle.manual.use')}
        </Button>
      </div>
    </section>
  )
}

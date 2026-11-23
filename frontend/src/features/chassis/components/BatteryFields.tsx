import { useTranslation } from 'react-i18next'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { BATTERY_TYPES, type BatteryForm, type BatteryType } from '../types'

interface Props {
  value: BatteryForm
  onChange: (next: BatteryForm) => void
  disabled?: boolean
}

/** The battery set: type, capacity, voltage, brand, purchase date, weight and how many. */
export function BatteryFields({ value, onChange, disabled }: Props) {
  const { t } = useTranslation('fleet')
  const set = (patch: Partial<BatteryForm>) => onChange({ ...value, ...patch })
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Field label={t('battery.type')}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            disabled={disabled}
            value={value.type}
            onChange={(e) => set({ type: e.target.value as BatteryType })}
          >
            {BATTERY_TYPES.map((b) => (
              <option key={b} value={b}>
                {t(`battery.types.${b}`)}
              </option>
            ))}
          </select>
        )}
      </Field>
      <TextField
        label={t('battery.count')}
        type="number"
        min={1}
        max={20}
        disabled={disabled}
        value={value.count}
        onChange={(e) => set({ count: e.target.value })}
      />
      <TextField
        label={t('battery.capacity')}
        type="number"
        min={0}
        step="0.01"
        disabled={disabled}
        value={value.capacity_ah}
        onChange={(e) => set({ capacity_ah: e.target.value })}
      />
      <TextField
        label={t('battery.voltage')}
        type="number"
        min={0}
        step="0.01"
        disabled={disabled}
        value={value.voltage_v}
        onChange={(e) => set({ voltage_v: e.target.value })}
      />
      <TextField
        label={t('battery.brand')}
        disabled={disabled}
        value={value.brand}
        onChange={(e) => set({ brand: e.target.value })}
      />
      <TextField
        label={t('battery.serial')}
        disabled={disabled}
        value={value.serial_no}
        onChange={(e) => set({ serial_no: e.target.value })}
      />
      <TextField
        label={t('battery.purchaseDate')}
        type="date"
        disabled={disabled}
        value={value.purchase_date}
        onChange={(e) => set({ purchase_date: e.target.value })}
      />
      <TextField
        label={t('battery.weight')}
        type="number"
        min={0}
        step="0.01"
        disabled={disabled}
        value={value.weight_kg}
        onChange={(e) => set({ weight_kg: e.target.value })}
      />
    </div>
  )
}

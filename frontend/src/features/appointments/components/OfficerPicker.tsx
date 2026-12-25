import { useTranslation } from 'react-i18next'
import { useLang } from '@/shared/i18n/useLang'
import type { OfficerOption } from '../api/appointmentApi'

/** The officers of an appointment, as checkboxes. */
export function OfficerPicker({
  options,
  value,
  onChange,
}: {
  options: OfficerOption[]
  value: string[]
  onChange: (ids: string[]) => void
}) {
  const { t } = useTranslation('appointments')
  const lang = useLang()
  return (
    <fieldset className="m-0 grid gap-1 border-0 p-0">
      <legend className="text-sm">{t('field.officers')}</legend>
      {options.map((o) => (
        <label key={o.id} className="flex min-h-11 items-center gap-2">
          <input
            type="checkbox"
            checked={value.includes(o.id)}
            onChange={(e) =>
              onChange(e.target.checked ? [...value, o.id] : value.filter((x) => x !== o.id))
            }
          />
          <span>
            {o.name}{' '}
            <span className="text-xs text-muted">{lang === 'bn' ? o.role_bn : o.role_en}</span>
          </span>
        </label>
      ))}
    </fieldset>
  )
}

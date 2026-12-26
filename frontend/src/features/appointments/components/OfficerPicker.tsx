import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Input } from '@/shared/components/ui/input'
import { useLang } from '@/shared/i18n/useLang'
import type { OfficerOption } from '../api/appointmentApi'

/** From this many people on, the list gets a search field. */
const LONG_LIST = 10

/** The officers of an appointment, as checkboxes. The chosen ones stay in sight during a search. */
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
  const [q, setQ] = useState('')
  const words = q.trim().toLowerCase()
  const shown = options.filter(
    (o) =>
      !words ||
      value.includes(o.id) ||
      `${o.name} ${o.role_bn} ${o.role_en}`.toLowerCase().includes(words),
  )
  return (
    <fieldset className="m-0 grid gap-1 border-0 p-0">
      <legend className="text-sm">{t('field.officers')}</legend>
      {options.length >= LONG_LIST ? (
        <Input
          type="search"
          className="min-h-11 max-w-sm"
          aria-label={t('findOfficer')}
          placeholder={t('findOfficer')}
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      ) : null}
      <div className="grid max-h-72 gap-1 overflow-y-auto">
        {shown.map((o) => (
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
        {shown.length === 0 ? <p className="m-0 text-sm text-muted">{t('noOfficer')}</p> : null}
      </div>
    </fieldset>
  )
}

import { useTranslation } from 'react-i18next'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { SettingEntry } from '../api/settingsApi'

/** Text shown for a stored value: Yes/No, a translated choice, a list, or the plain value. */
export function useDisplayValue() {
  const { t } = useTranslation('settings')
  const lang = useLang()
  // an amount reads in the digits of the page; a text (a code, a prefix) stays as it was typed
  const digits = (v: string) => (lang === 'bn' && /^[\d., ]+$/.test(v) ? toBnDigits(v) : v)
  return (entry: SettingEntry, value: unknown): string => {
    if (entry.key === 'CITY_LOGO')
      return t(value ? 'registry.logoUploaded' : 'registry.logoBundled')
    if (entry.type === 'bool') return t(value ? 'registry.yes' : 'registry.no')
    if (entry.type === 'choice')
      return t(`registry.choice.${String(value)}`, { defaultValue: String(value) })
    if (Array.isArray(value)) return value.length ? digits(value.join(', ')) : t('registry.none')
    return value === null || value === undefined || value === ''
      ? '—'
      : (entry.type === 'int' || entry.type === 'decimal') && !entry.key.endsWith('_PORT')
        ? digits(String(value))
        : String(value)
  }
}

/** The form state of a stored value, and back. Lists are one item per line. */
export function toDraft(entry: SettingEntry): string {
  const v = entry.value
  if (Array.isArray(v)) return v.join('\n')
  return v === null || v === undefined ? '' : String(v)
}

export function fromDraft(entry: SettingEntry, draft: string): unknown {
  if (entry.type === 'bool') return draft === 'true'
  if (entry.type === 'int') return draft.trim() === '' ? Number.NaN : Number(draft)
  if (entry.type === 'json') {
    const items = draft
      .split(/[\n,]/)
      .map((x) => x.trim())
      .filter(Boolean)
    return entry.item === 'int' ? items.map(Number) : items
  }
  return draft
}

export function valueValid(entry: SettingEntry, value: unknown): boolean {
  if (entry.type === 'int') return typeof value === 'number' && Number.isFinite(value)
  if (entry.type === 'json' && entry.item === 'int')
    return Array.isArray(value) && value.every((n) => Number.isInteger(n))
  return value !== undefined && value !== null
}

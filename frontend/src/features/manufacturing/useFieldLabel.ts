import { useTranslation } from 'react-i18next'

/** The label of a field the server named, for example `company.tin_no` or `owners.0.nid`. */
export function useFieldLabel() {
  const { t } = useTranslation('manufacturer')
  return (path: string) => {
    const parts = path.split('.')
    const field = parts.at(-1) ?? ''
    const row = parts.find((p) => /^\d+$/.test(p))
    const key = parts.length === 1 ? 'section' : 'field'
    const text = t(`application.${key}.${field}`, { defaultValue: field })
    return row ? `${text} (${Number(row) + 1})` : text
  }
}

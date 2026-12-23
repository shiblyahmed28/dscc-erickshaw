import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'

export interface CounterDraft {
  id: string
  application_no: string
  state_label: { bn: string; en: string }
  created_at?: string
  applicant_name_bn?: string
  applicant_name_en?: string
  documents: { id: string; file_name: string }[]
}

/** The operator's counter applications that are not submitted yet (G-017): leaving the counter
 * page no longer strands one. */
export function CounterDrafts<T extends CounterDraft>({
  rows,
  onResume,
}: {
  rows: T[] | undefined
  onResume: (row: T) => void
}) {
  const { t, i18n } = useTranslation('common')
  if (!Array.isArray(rows) || rows.length === 0) return null
  const en = i18n.language === 'en'
  return (
    <section
      aria-label={t('counterDrafts.title')}
      className="grid gap-2 rounded-xl border border-line bg-surface p-4"
    >
      <h2 className="m-0 text-base font-semibold">{t('counterDrafts.title')}</h2>
      <ul className="m-0 grid list-none gap-2 p-0">
        {rows.map((row) => (
          <li key={row.id} className="flex flex-wrap items-center justify-between gap-2">
            <span>
              <b>{(en && row.applicant_name_en) || row.applicant_name_bn}</b>
              {row.application_no ? ` · ${row.application_no}` : ''}
              {' · '}
              {en ? row.state_label.en : row.state_label.bn}
              {row.documents.length ? (
                <span className="block text-xs text-muted">
                  {t('counterDrafts.attached')}: {row.documents.map((d) => d.file_name).join(', ')}
                </span>
              ) : null}
            </span>
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              onClick={() => onResume(row)}
            >
              {t('counterDrafts.resume')}
            </Button>
          </li>
        ))}
      </ul>
    </section>
  )
}

import { useTranslation } from 'react-i18next'
import { historyNote } from '@/features/approvals/historyNote'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { LicenceApp } from '../api/licenceAppApi'

/** The status history of a licence application, for the one who applied. */
export function AppHistory({ app }: { app: LicenceApp }) {
  const { t } = useTranslation('licences')
  const { t: tw } = useTranslation('approvals')
  const lang = useLang()
  if (app.history.length === 0) return null // the fee comes before the first entry
  return (
    <section className="grid gap-2" aria-labelledby="licence-app-history">
      <h2 id="licence-app-history" className="m-0 text-base font-semibold">
        {t('apps.app.history')}
      </h2>
      <ol className="m-0 grid list-none gap-1 p-0">
        {app.history.map((h) => (
          <li key={`${h.state}-${h.at}`} className="text-sm">
            {lang === 'bn' ? h.label.bn : h.label.en || h.label.bn} ·{' '}
            <span className="text-muted">{formatDateTime(h.at, lang)}</span>
            {h.note ? <span className="block">{historyNote(h.note, tw)}</span> : null}
          </li>
        ))}
      </ol>
    </section>
  )
}

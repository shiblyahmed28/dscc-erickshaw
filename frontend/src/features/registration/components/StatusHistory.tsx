import { useTranslation } from 'react-i18next'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useRegistrationHistory } from '../api/registrationApi'

/** Every change of the registration's standing, with who made it and why. */
export function StatusHistory({ registrationId }: { registrationId: string }) {
  const { t } = useTranslation('registration')
  const lang = useLang()
  const q = useRegistrationHistory(registrationId)
  if (!Array.isArray(q.data) || q.data.length === 0) return null
  return (
    <div className="grid gap-1">
      <h3 className="m-0 text-sm font-semibold">{t('history.title')}</h3>
      <ol className="m-0 grid list-none gap-1 p-0 text-sm" aria-label={t('history.title')}>
        {q.data.map((row) => (
          <li key={`${row.at}-${row.to_status}`} className="flex flex-wrap gap-x-2">
            <strong>{t(`regStatus.${row.to_status}`, row.to_status)}</strong>
            <span className="text-muted">{formatDateTime(row.at, lang)}</span>
            <span className="text-muted">
              {(lang === 'bn' && row.actor_name_bn) || row.actor_name || t('history.system')}
            </span>
            {/* the reason the system writes on issuance is stored in English */}
            {row.reason ? (
              <span>{row.reason === 'Issued' ? t('history.issued') : row.reason}</span>
            ) : null}
          </li>
        ))}
      </ol>
    </div>
  )
}

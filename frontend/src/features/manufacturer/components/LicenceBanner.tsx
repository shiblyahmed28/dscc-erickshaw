import { useTranslation } from 'react-i18next'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { usePortalMe } from '../api/portalApi'

/** The manufacturer's licence at the top of every portal page; adding and submitting stop when it
 * is not valid. */
export function LicenceBanner() {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const me = usePortalMe()
  if (!me.data) return null
  const m = me.data
  const valid = m.licence_valid
  const daysLeft = m.licence_days_left
  const soon = valid && daysLeft !== null && daysLeft <= 30
  return (
    <div
      role="status"
      className={`rounded-2xl border p-3 text-sm ${valid ? (soon ? 'border-warn text-warn' : 'border-line bg-soft') : 'border-bad text-bad'}`}
    >
      <strong>{lang === 'bn' ? m.name_bn : m.name_en}</strong> · {t('licence.no')} {m.licence_no} ·{' '}
      {valid
        ? t('licence.validTo', {
            date: m.licence_valid_to ? formatDate(m.licence_valid_to, lang) : '',
          })
        : t('licence.invalid')}{' '}
      · {t('licence.seats', { seats: m.seats.map((n) => formatNumber(n, lang)).join(', ') })}
      {soon ? (
        <p className="m-0 mt-1 font-semibold" data-testid="licence-soon">
          {t('licence.soon', { days: formatNumber(Math.max(daysLeft, 0), lang) })}
        </p>
      ) : null}
    </div>
  )
}

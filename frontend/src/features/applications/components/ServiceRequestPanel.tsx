import { useTranslation } from 'react-i18next'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { ServiceRequestRow } from '../types'

/** What a service or transfer request wants to change: the value when it was asked beside the
 * requested one. The officer approves exactly this. */
export function ServiceRequestPanel({ rows }: { rows: ServiceRequestRow[] }) {
  const { t } = useTranslation('applications')
  const { t: tf } = useTranslation('fleet')
  const { t: tr } = useTranslation('registration')
  const lang = useLang()
  const show = (key: string, value: string) => {
    if (!value) return '—'
    if (key === 'battery_type') return tf(`battery.types.${value}`, value)
    if (key === 'shift') return tf(`shift.${value}`, value)
    // a duplicate's reason is a code; a cancellation's reason is the owner's own words
    if (key === 'reason') return t(`requested.reason.${value}`, value)
    if (key === 'action') return tr(value === 'ADD' ? 'service.add' : 'service.remove')
    if (['battery_count', 'capacity_ah', 'voltage_v'].includes(key) && lang === 'bn')
      return toBnDigits(value)
    return value
  }
  return (
    <section
      aria-label={t('requested.title')}
      className="grid gap-2 rounded-xl border-2 border-brand bg-surface p-4"
    >
      <h3 className="m-0 text-sm font-semibold">{t('requested.title')}</h3>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr>
              <th scope="col" className="p-2 text-start">
                {t('requested.item')}
              </th>
              <th scope="col" className="p-2 text-start">
                {t('requested.current')}
              </th>
              <th scope="col" className="p-2 text-start">
                {t('requested.new')}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key} className="border-t border-line align-top">
                <th scope="row" className="p-2 text-start font-medium">
                  {t(`requested.key.${row.key}`, row.key)}
                </th>
                <td className="p-2 text-muted">{show(row.key, row.before)}</td>
                <td className="p-2 font-semibold">{show(row.key, row.after)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

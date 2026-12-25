import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Button } from '@/shared/components/ui/button'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { RenewalDue } from '../hooks/useRenewalsDue'

/** On the to-do card: a fitness certificate or a licence that ends soon or has ended. The page it
 * opens starts the renewal. */
export function RenewalsDue({ renewals }: { renewals: RenewalDue[] }) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  if (renewals.length === 0) return null
  return (
    <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('renewals.title')}>
      {renewals.map((r) => (
        <li
          key={r.id}
          data-testid="renewal-due"
          className="grid gap-1 rounded-lg border border-warn bg-warn/10 p-3 text-ink"
        >
          <span className="font-semibold">{t(`renewals.${r.kind}`, { no: r.no })}</span>
          {r.until ? (
            <span className="text-sm">
              {t(r.expired ? 'renewals.ended' : 'renewals.ends', {
                date: formatDate(r.until, lang),
              })}
            </span>
          ) : null}
          <Button asChild className="min-h-11 justify-self-start">
            <Link to={r.kind === 'FITNESS' ? '/vehicles' : '/licences'}>{t('renewals.open')}</Link>
          </Button>
        </li>
      ))}
    </ul>
  )
}

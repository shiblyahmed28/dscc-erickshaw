import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { OpenBill } from '../hooks/useOpenBills'

/** The unpaid bills on the citizen's to-do card: a fine, a yearly renewal, any other invoice. */
export function OpenBills({ bills }: { bills: OpenBill[] }) {
  const { t } = useTranslation(['citizen', 'finance'])
  const lang = useLang()
  if (bills.length === 0) return null
  return (
    <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('citizen:home.bills')}>
      {bills.map((b) => (
        <li
          key={b.id}
          data-testid="open-bill"
          className="grid gap-1 rounded-lg border border-warn bg-warn/10 p-3 text-ink"
        >
          <span className="font-semibold">{t(`finance:kind.${b.kind}`)}</span>
          <span className="text-sm">
            {t('citizen:nextStep.amount', { amount: formatMoney(b.balance, lang) })}
          </span>
          <span className="text-sm">
            {t('citizen:nextStep.due', { date: formatDate(b.due_date, lang) })}
          </span>
          <Button asChild className="min-h-11 justify-self-start">
            <Link to={`/dues/${b.id}/pay`}>{t('finance:invoice.pay')}</Link>
          </Button>
        </li>
      ))}
    </ul>
  )
}

import { useTranslation } from 'react-i18next'
import { Section } from '@/features/profiles/components/parts'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { DuesBlockData } from '../types'
import { CycleTimeline } from './CycleTimeline'
import { WaiveCycles } from './WaiveCycles'
import { InvoiceChip } from './InvoiceChips'

/** The "Dues" section of the vehicle profile: arrears, open invoices, the annual cycles. */
export function DuesBlock({ dues }: { dues: DuesBlockData | null }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  return (
    <Section title={t('dues.title')}>
      {dues === null ? (
        <p className="m-0 text-sm text-muted">{t('dues.none')}</p>
      ) : (
        <div className="grid gap-3">
          <p className="m-0 text-sm">
            {t('dues.arrears')}:{' '}
            <strong className={Number(dues.arrears) > 0 ? 'text-bad' : ''}>
              {formatMoney(dues.arrears, lang)}
            </strong>
          </p>
          {dues.invoices.length > 0 ? (
            <ul className="m-0 grid list-none gap-1 p-0" aria-label={t('dues.open')}>
              {dues.invoices.map((i) => (
                <li key={i.id} className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-mono text-xs">{i.invoice_no}</span>
                  <span>{t(`kind.${i.kind}`)}</span>
                  <strong>{formatMoney(i.balance, lang)}</strong>
                  <span className="text-muted">{formatDate(i.due_date, lang)}</span>
                  <InvoiceChip status={i.status} />
                </li>
              ))}
            </ul>
          ) : null}
          <CycleTimeline cycles={dues.cycles} total={dues.years} />
          <WaiveCycles cycles={dues.cycles} />
          {dues.cycles.some((c) => c.request_no) ? (
            <ul className="m-0 grid list-none gap-1 p-0 text-sm" aria-label={t('cycle.requests')}>
              {dues.cycles
                .filter((c) => c.request_no)
                .map((c) => (
                  <li key={c.id} className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs">{c.request_no}</span>
                    <span className="text-muted">
                      {formatDate(c.period_start, lang)} – {formatDate(c.period_end, lang)}
                    </span>
                    <span>{t(`cycle.status.${c.status}`)}</span>
                  </li>
                ))}
            </ul>
          ) : null}
        </div>
      )}
    </Section>
  )
}

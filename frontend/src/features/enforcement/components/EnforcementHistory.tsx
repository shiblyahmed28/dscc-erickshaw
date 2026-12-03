import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useAccess } from '@/shared/auth/useAccess'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip } from '@/shared/components/StatusChip'
import { useApiError } from '@/shared/api/useApiError'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type HistorySubject, useHistory } from '../api/accidentApi'
import { ACCIDENT_STATUS_VARIANT, CASE_STATUS_VARIANT } from '../status'

/** Who may see the panel at all; each list inside is cut again by the reader's own scope. */
const HISTORY_PERMISSIONS = ['case.manage', 'case.view', 'accident.record', 'accident.manage']

/** Cases, fines and accidents of one vehicle, person or driving licence (X4.2), with links. */
export function EnforcementHistory({ subject }: { subject: HistorySubject }) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const allowed = access.hasAny(...HISTORY_PERMISSIONS)
  const q = useHistory(subject, allowed)
  if (!allowed) return null
  const title = t('enforcement.history.title')
  return (
    <section aria-label={title} className="grid gap-3 rounded-xl border border-line bg-surface p-4">
      <h2 className="m-0 text-base font-semibold">{title}</h2>
      {q.isLoading ? <LoadingState /> : null}
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : null}
      {q.data ? (
        <>
          {q.data.unpaid_total !== '0.00' ? (
            <p className="m-0 text-sm font-semibold text-bad">
              {t('enforcement.history.unpaid', {
                amount: formatMoney(q.data.unpaid_total, lang),
              })}
            </p>
          ) : null}
          {q.data.case_count === 0 && q.data.accident_count === 0 ? (
            <p className="m-0 text-sm text-muted">{t('enforcement.history.none')}</p>
          ) : null}
          {q.data.cases.length > 0 ? (
            <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('enforcement.title')}>
              {q.data.cases.map((c) => (
                <li key={c.id} className="flex flex-wrap items-center gap-2 text-sm">
                  <Link
                    to={`/enforcement/${c.id}`}
                    className="min-h-11 content-center font-mono underline"
                  >
                    {c.case_no}
                  </Link>
                  <span>{formatDate(c.on, lang)}</span>
                  <span>{lang === 'bn' ? c.offence_bn : c.offence_en}</span>
                  <StatusChip variant={CASE_STATUS_VARIANT[c.status]}>
                    {t(`enforcement.statuses.${c.status}`)}
                  </StatusChip>
                  <span className="ms-auto">
                    {formatMoney(c.amount, lang)}
                    {c.invoice_status
                      ? ` · ${t(`enforcement.invoiceStatus.${c.invoice_status}`, {
                          defaultValue: c.invoice_status,
                        })}`
                      : ''}
                  </span>
                </li>
              ))}
            </ul>
          ) : null}
          {q.data.accidents.length > 0 ? (
            <ul
              className="m-0 grid list-none gap-2 p-0"
              aria-label={t('enforcement.accident.title')}
            >
              {q.data.accidents.map((a) => (
                <li key={a.id} className="flex flex-wrap items-center gap-2 text-sm">
                  <Link
                    to={`/enforcement/accidents/${a.id}`}
                    className="min-h-11 content-center font-mono underline"
                  >
                    {a.accident_no}
                  </Link>
                  <span>{formatDate(a.on, lang)}</span>
                  <span>{lang === 'bn' ? a.place_bn : a.place_en}</span>
                  <StatusChip variant={ACCIDENT_STATUS_VARIANT[a.status]}>
                    {t(`enforcement.accident.statuses.${a.status}`)}
                  </StatusChip>
                </li>
              ))}
            </ul>
          ) : null}
        </>
      ) : null}
    </section>
  )
}

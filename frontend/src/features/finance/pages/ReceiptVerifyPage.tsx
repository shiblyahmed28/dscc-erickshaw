import { useTranslation } from 'react-i18next'
import { useParams } from 'react-router'
import { usePublicReceipt } from '../api/receiptApi'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

/**
 * The public page a receipt's QR opens: `{CITIZEN_BASE_URL}/citizen/receipt/<token>`.
 *
 * The citizen SPA is mounted under `/citizen` (frontend/src/apps/citizen/main.tsx), so the route
 * is relative here and the basename supplies the prefix (X9.1 H.4 (3), ADR-X73).
 *
 * No login and nothing but the summary (ADR-X12): the receipt number, the date, the amount, the
 * channel, the payee and the state. The payer's name is in full — the page is opened by the
 * payer, and it never shows a NID, a mobile number, an address or a transaction id.
 */
export default function ReceiptVerifyPage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const { token } = useParams()
  const q = usePublicReceipt(token ?? null)
  const r = q.data
  return (
    <div className="grid gap-4">
      <PageHeader title={t('receipt.title')} subtitle={t('receipt.subtitle')} />
      {q.isLoading ? <LoadingState /> : null}
      {q.isError ? (
        <p role="alert" className="m-0 text-sm text-danger">
          {t('receipt.notFound')}
        </p>
      ) : null}
      {r ? (
        <dl className="m-0 grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
          <Field label={t('receipt.receiptNo')} value={r.receipt_no} mono />
          <Field label={t('receipt.issuedOn')} value={formatDate(r.issued_on, lang)} />
          <Field label={t('receipt.amount')} value={formatMoney(r.amount, lang)} strong />
          <Field
            label={t('receipt.channel')}
            value={t(`dashboard:channel.${r.channel}`, { defaultValue: r.channel })}
          />
          <Field
            label={t('receipt.payee')}
            value={t(`day.payee.${r.payee}`, { defaultValue: r.payee })}
          />
          <Field label={t('receipt.invoiceNo')} value={r.invoice_no} mono />
          <Field
            label={t('receipt.payer')}
            value={
              lang === 'bn'
                ? r.payer_name_bn || r.payer_name_en
                : r.payer_name_en || r.payer_name_bn
            }
          />
          <div className="grid gap-1">
            <dt className="text-sm text-muted">{t('receipt.status')}</dt>
            <dd className="m-0">
              <StatusChip variant={r.status === 'VALID' ? 'good' : 'critical'}>
                {t(`receipt.state.${r.status}`)}
              </StatusChip>
            </dd>
          </div>
        </dl>
      ) : null}
    </div>
  )
}

function Field({
  label,
  value,
  mono,
  strong,
}: {
  label: string
  value: string
  mono?: boolean
  strong?: boolean
}) {
  return (
    <div className="grid gap-1">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className={`m-0 ${mono ? 'font-mono' : ''} ${strong ? 'font-semibold' : ''}`}>{value}</dd>
    </div>
  )
}

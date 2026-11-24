import { useTranslation } from 'react-i18next'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

/** What a fee quote or an invoice comes to (R4.1); the server sends the figures, never the screen. */
export interface FeeSummary {
  base: string
  vat: string
  tax: string
  total: string
  show_tax: boolean
  vat_rate: string
  vat_label_bn?: string
  vat_label_en?: string
  tax_mode?: string
  tax_rate?: string
  tax_value?: string
  tax_label_bn?: string
  tax_label_en?: string
}

const trim = (v: string) => Number(v)

/** Base fee, VAT (with its rate), Tax (only when charged or the setting says to show it) and the
 * total payable with VAT included. */
export function FeeBreakdown({ summary }: { summary: FeeSummary }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const vatLabel =
    (lang === 'bn' ? summary.vat_label_bn : summary.vat_label_en) || t('breakdown.vat')
  const taxLabel =
    (lang === 'bn' ? summary.tax_label_bn : summary.tax_label_en) || t('breakdown.tax')
  const taxRate = summary.tax_rate ?? summary.tax_value ?? '0'
  const taxSuffix =
    summary.tax_mode === 'PERCENT' && trim(taxRate) > 0
      ? ` (${formatNumber(trim(taxRate), lang)}%)`
      : ''
  return (
    <dl
      className="m-0 grid gap-1 text-sm"
      aria-label={t('breakdown.title')}
      data-testid="fee-breakdown"
    >
      <div className="flex justify-between gap-4">
        <dt>{t('breakdown.base')}</dt>
        <dd className="m-0">{formatMoney(summary.base, lang)}</dd>
      </div>
      <div className="flex justify-between gap-4">
        <dt>
          {vatLabel} ({formatNumber(trim(summary.vat_rate), lang)}%)
        </dt>
        <dd className="m-0">{formatMoney(summary.vat, lang)}</dd>
      </div>
      {summary.show_tax ? (
        <div className="flex justify-between gap-4">
          <dt>
            {taxLabel}
            {taxSuffix}
          </dt>
          <dd className="m-0">{formatMoney(summary.tax, lang)}</dd>
        </div>
      ) : null}
      <div className="flex justify-between gap-4 border-t border-line pt-1 text-base font-semibold">
        <dt>{t('breakdown.total')}</dt>
        <dd className="m-0">{formatMoney(summary.total, lang)}</dd>
      </div>
    </dl>
  )
}

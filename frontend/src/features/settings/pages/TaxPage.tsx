import type { TFunction } from 'i18next'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { useMe } from '@/shared/auth/useMe'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { previewTax, useTax, useTaxActions } from '../api/settingsApi'
import { MushakSettingsCard } from '../components/MushakSettingsCard'
import { ChangeVersionDialog } from '../components/ChangeVersionDialog'
import { VersionList } from '../components/VersionList'
import type { TaxPreview, TaxVersion } from '../types'

const RATE = /^\d+(\.\d{1,2})?$/

function describe(v: TaxVersion, t: TFunction<'settings'>, n: (x: number) => string) {
  const tax =
    Number(v.tax_value) === 0
      ? t('tax.taxNone')
      : v.tax_mode === 'PERCENT'
        ? t('tax.taxPercent', { value: n(Number(v.tax_value)) })
        : t('tax.taxFixed', { value: n(Number(v.tax_value)) })
  return `${t('tax.vatValue', { value: n(Number(v.vat_rate)) })} · ${tax}`
}

/** Settings → VAT and Tax: the rates in force, the history, a change with a preview, a calculator. */
export default function TaxPage() {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const apiError = useApiError()
  const me = useMe()
  const q = useTax()
  const actions = useTaxActions()
  const n = (x: number) => formatNumber(x, lang)
  const [changing, setChanging] = useState(false)
  const [deleting, setDeleting] = useState<TaxVersion | null>(null)
  const [f, setF] = useState({
    vat_rate: '15',
    tax_mode: 'PERCENT' as 'PERCENT' | 'FIXED',
    tax_value: '0',
    vat_label_bn: 'ভ্যাট',
    vat_label_en: 'VAT',
    tax_label_bn: 'উৎসে কর',
    tax_label_en: 'Tax',
    show_tax_when_zero: false,
  })

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const current = q.data.current
  const valid =
    RATE.test(f.vat_rate.trim()) &&
    Number(f.vat_rate) <= 100 &&
    RATE.test(f.tax_value.trim()) &&
    (f.tax_mode === 'FIXED' || Number(f.tax_value) <= 100) &&
    [f.vat_label_bn, f.vat_label_en, f.tax_label_bn, f.tax_label_en].every((x) => x.trim())

  const startChange = () => {
    if (current)
      setF({
        vat_rate: String(Number(current.vat_rate)),
        tax_mode: current.tax_mode,
        tax_value: String(Number(current.tax_value)),
        vat_label_bn: current.vat_label_bn,
        vat_label_en: current.vat_label_en,
        tax_label_bn: current.tax_label_bn,
        tax_label_en: current.tax_label_en,
        show_tax_when_zero: current.show_tax_when_zero,
      })
    setChanging(true)
  }
  const body = () => ({
    ...f,
    vat_rate: f.vat_rate.trim(),
    tax_value: f.tax_value.trim(),
  })

  return (
    <div className="grid gap-4">
      <PageHeader title={t('tax.title')} subtitle={t('tax.subtitle')} />
      <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
        <h2 className="m-0 text-base font-semibold">{t('tax.current')}</h2>
        {current ? (
          <p className="m-0 text-lg font-semibold" data-testid="tax-current">
            {describe(current, t, n)}
          </p>
        ) : (
          <p className="m-0 text-bad">{t('tax.none')}</p>
        )}
        <p className="m-0 text-sm text-muted">{t('tax.taxNote')}</p>
        <Can perm="finance.tax_manage">
          <div>
            <Button onClick={startChange}>{t('tax.change')}</Button>
          </div>
        </Can>
      </section>
      <section className="grid gap-2">
        <h2 className="m-0 text-base font-semibold">{t('tax.history')}</h2>
        <VersionList
          versions={q.data.versions}
          labels={{ editFuture: 'tax.editFuture', deleteFuture: 'tax.deleteFuture' }}
          render={(v) => describe(v, t, n)}
          onDelete={me.data?.permissions.includes('finance.tax_manage') ? setDeleting : undefined}
        />
      </section>
      <Calculator rates={current} />
      <MushakSettingsCard />
      <ChangeVersionDialog
        open={changing}
        title={t('tax.changeTitle')}
        description={t('tax.changeHint')}
        isSuperAdmin={me.data?.is_super_admin === true}
        valueValid={valid}
        preview={async (i) => (await actions.change({ ...i, ...body() }, true)).plan}
        submit={(i) => actions.change({ ...i, ...body() }, false)}
        successMessage={t('tax.saved')}
        onClose={() => setChanging(false)}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={t('tax.vatRate')}
            inputMode="decimal"
            value={f.vat_rate}
            onChange={(e) => setF({ ...f, vat_rate: e.target.value })}
          />
          <Field label={t('tax.taxMode')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={f.tax_mode}
                onChange={(e) => setF({ ...f, tax_mode: e.target.value as 'PERCENT' | 'FIXED' })}
              >
                <option value="PERCENT">{t('tax.modePercent')}</option>
                <option value="FIXED">{t('tax.modeFixed')}</option>
              </select>
            )}
          </Field>
          <TextField
            label={f.tax_mode === 'PERCENT' ? t('tax.taxPercentLabel') : t('tax.taxFixedLabel')}
            inputMode="decimal"
            value={f.tax_value}
            onChange={(e) => setF({ ...f, tax_value: e.target.value })}
          />
          <label className="flex items-center gap-2 self-end text-sm">
            <input
              type="checkbox"
              checked={f.show_tax_when_zero}
              onChange={(e) => setF({ ...f, show_tax_when_zero: e.target.checked })}
            />
            {t('tax.showWhenZero')}
          </label>
          <TextField
            label={t('tax.vatLabelBn')}
            value={f.vat_label_bn}
            onChange={(e) => setF({ ...f, vat_label_bn: e.target.value })}
          />
          <TextField
            label={t('tax.vatLabelEn')}
            value={f.vat_label_en}
            onChange={(e) => setF({ ...f, vat_label_en: e.target.value })}
          />
          <TextField
            label={t('tax.taxLabelBn')}
            value={f.tax_label_bn}
            onChange={(e) => setF({ ...f, tax_label_bn: e.target.value })}
          />
          <TextField
            label={t('tax.taxLabelEn')}
            value={f.tax_label_en}
            onChange={(e) => setF({ ...f, tax_label_en: e.target.value })}
          />
        </div>
      </ChangeVersionDialog>
      <ConfirmDialog
        open={deleting !== null}
        title={t('tax.deleteTitle')}
        description={t('tax.deleteBody')}
        requireReason
        destructive
        confirmLabel={t('tax.deleteFuture')}
        onCancel={() => setDeleting(null)}
        onConfirm={(reason) => {
          const target = deleting
          setDeleting(null)
          if (target)
            void actions
              .remove(target.id, reason, false)
              .then(() => toast.success(t('tax.deleted')))
              .catch((e: unknown) => toast.error(apiError(e)))
        }}
      />
    </div>
  )
}

/** Try an amount under the rates in force (or any rates typed here): nothing is saved. */
function Calculator({ rates }: { rates: TaxVersion | null }) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const apiError = useApiError()
  const [amount, setAmount] = useState('1000')
  const [vat, setVat] = useState(rates?.vat_rate ? String(Number(rates.vat_rate)) : '15')
  const [mode, setMode] = useState<'PERCENT' | 'FIXED'>(rates?.tax_mode ?? 'PERCENT')
  const [taxValue, setTaxValue] = useState(rates ? String(Number(rates.tax_value)) : '0')
  const [out, setOut] = useState<TaxPreview | null>(null)
  const [error, setError] = useState<string | null>(null)
  const run = () => {
    setError(null)
    previewTax({
      amount: amount.trim(),
      quantity: 1,
      vat_rate: vat.trim(),
      tax_mode: mode,
      tax_value: taxValue.trim(),
      vat_applicable: true,
      tax_applicable: true,
    })
      .then(setOut)
      .catch((e: unknown) => setError(apiError(e)))
  }
  return (
    <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
      <h2 className="m-0 text-base font-semibold">{t('tax.calculator')}</h2>
      <div className="grid gap-3 sm:grid-cols-4">
        <TextField
          label={t('tax.calcAmount')}
          inputMode="decimal"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
        />
        <TextField
          label={t('tax.vatRate')}
          inputMode="decimal"
          value={vat}
          onChange={(e) => setVat(e.target.value)}
        />
        <Field label={t('tax.taxMode')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={mode}
              onChange={(e) => setMode(e.target.value as 'PERCENT' | 'FIXED')}
            >
              <option value="PERCENT">{t('tax.modePercent')}</option>
              <option value="FIXED">{t('tax.modeFixed')}</option>
            </select>
          )}
        </Field>
        <TextField
          label={t('tax.taxValue')}
          inputMode="decimal"
          value={taxValue}
          onChange={(e) => setTaxValue(e.target.value)}
        />
      </div>
      <div>
        <Button variant="outline" onClick={run}>
          {t('tax.calculate')}
        </Button>
      </div>
      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      {out ? (
        <dl className="m-0 grid gap-1 text-sm" data-testid="tax-calc">
          <div className="flex justify-between">
            <dt>{t('tax.calcBase')}</dt>
            <dd className="m-0">{formatMoney(out.base, lang)}</dd>
          </div>
          <div className="flex justify-between">
            <dt>{t('tax.calcVat')}</dt>
            <dd className="m-0">{formatMoney(out.vat, lang)}</dd>
          </div>
          <div className="flex justify-between">
            <dt>{t('tax.calcTax')}</dt>
            <dd className="m-0">{formatMoney(out.tax, lang)}</dd>
          </div>
          <div className="flex justify-between font-semibold">
            <dt>{t('tax.calcTotal')}</dt>
            <dd className="m-0">{formatMoney(out.total, lang)}</dd>
          </div>
        </dl>
      ) : null}
    </section>
  )
}

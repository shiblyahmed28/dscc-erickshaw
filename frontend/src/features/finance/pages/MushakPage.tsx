import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { TextField, Field, selectClass } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney, formatNumber, pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  downloadMushak,
  mushakPdf,
  useMushakActions,
  useMushakRegister,
  useMushakSettings,
  useVatSummary,
} from '../api/financeApi'
import type { MushakFilters, MushakRow } from '../types'

function Tile({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid gap-0.5 rounded-xl border border-line bg-surface p-3">
      <span className="text-xs text-muted">{label}</span>
      <strong className="text-lg">{value}</strong>
    </div>
  )
}

function Summary({ f }: { f: Pick<MushakFilters, 'date_from' | 'date_to'> }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const [group, setGroup] = useState<'month' | 'fy'>('month')
  const q = useVatSummary({ ...f, group })
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data) return <ErrorState onRetry={() => void q.refetch()} />
  const s = q.data
  return (
    <section className="grid gap-3" aria-label={t('mushak.summary')} data-testid="vat-summary">
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        <Tile label={t('mushak.documents')} value={formatNumber(s.documents, lang)} />
        <Tile label={t('mushak.base')} value={formatMoney(s.base, lang)} />
        <Tile label={t('mushak.vat')} value={formatMoney(s.vat, lang)} />
        <Tile label={t('mushak.tax')} value={formatMoney(s.tax, lang)} />
        <Tile label={t('mushak.refundVat')} value={formatMoney(s.refund_vat, lang)} />
        <Tile label={t('mushak.netVat')} value={formatMoney(s.net_vat, lang)} />
        <Tile label={t('mushak.cancelledDocs')} value={formatNumber(s.cancelled_documents, lang)} />
        <Tile label={t('mushak.cancelledVat')} value={formatMoney(s.cancelled_vat, lang)} />
      </div>
      <Field label={t('mushak.group')}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={group}
            onChange={(e) => setGroup(e.target.value as 'month' | 'fy')}
          >
            <option value="month">{t('mushak.byMonth')}</option>
            <option value="fy">{t('mushak.byFy')}</option>
          </select>
        )}
      </Field>
      <table className="w-full text-sm">
        <thead>
          <tr className="text-start text-muted">
            <th className="text-start">{t('mushak.period')}</th>
            <th className="text-end">{t('mushak.documents')}</th>
            <th className="text-end">{t('mushak.base')}</th>
            <th className="text-end">{t('mushak.vat')}</th>
            <th className="text-end">{t('mushak.tax')}</th>
          </tr>
        </thead>
        <tbody>
          {s.periods.map((p) => (
            <tr key={p.period}>
              <td>{lang === 'bn' ? toBnDigits(p.period) : p.period}</td>
              <td className="text-end">{formatNumber(p.count, lang)}</td>
              <td className="text-end">{formatMoney(p.base, lang)}</td>
              <td className="text-end">{formatMoney(p.vat, lang)}</td>
              <td className="text-end">{formatMoney(p.tax, lang)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

function Row({ m }: { m: MushakRow }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const actions = useMushakActions()
  const [asking, setAsking] = useState(false)
  return (
    <li className="grid gap-1 rounded-xl border border-line bg-surface p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm font-semibold">{m.serial}</span>
        <span
          className={`rounded-full px-2 text-xs ${m.status === 'CANCELLED' ? 'bg-bad/10 text-bad' : 'bg-good/10 text-good'}`}
        >
          {t(`mushak.status.${m.status}`)}
        </span>
        <strong className="ms-auto">{formatMoney(m.total_amount, lang)}</strong>
      </div>
      <div className="flex flex-wrap gap-3 text-xs text-muted">
        <span>{m.invoice_no}</span>
        <span>{pickLang(m as unknown as Record<string, unknown>, 'payer_name', lang)}</span>
        <span>{formatDate(m.issued_at, lang)}</span>
        <span>
          {t('mushak.vat')}: {formatMoney(m.vat_amount, lang)}
        </span>
        {m.zone_code ? <span>{m.zone_code}</span> : null}
      </div>
      {m.status === 'CANCELLED' ? <p className="m-0 text-xs text-bad">{m.cancel_reason}</p> : null}
      <div className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          onClick={() =>
            void mushakPdf(`/finance/mushak/${m.id}/pdf/`).catch((e: unknown) =>
              toast.error(apiError(e)),
            )
          }
        >
          {t('mushak.pdf')}
        </Button>
        {/* a write: the server asks for the same right as cancelling (B-143) */}
        <Can perm="finance.mushak_cancel">
          <Button
            variant="outline"
            disabled={actions.regenerate.isPending}
            onClick={() =>
              actions.regenerate
                .mutateAsync(m.id)
                .then(() => toast.success(t('mushak.regenerated')))
                .catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('mushak.regenerate')}
          </Button>
        </Can>
        {m.status === 'ISSUED' ? (
          <Can perm="finance.mushak_cancel">
            <Button variant="outline" onClick={() => setAsking(true)}>
              {t('mushak.cancel')}
            </Button>
          </Can>
        ) : null}
      </div>
      {asking ? (
        <ConfirmDialog
          open
          title={t('mushak.cancelTitle', { serial: m.serial })}
          confirmLabel={t('mushak.cancel')}
          requireReason
          destructive
          onCancel={() => setAsking(false)}
          onConfirm={(reason) =>
            actions.cancel
              .mutateAsync({ id: m.id, reason })
              .then(() => {
                setAsking(false)
                toast.success(t('mushak.cancelled'))
              })
              .catch((e: unknown) => toast.error(apiError(e)))
          }
        />
      ) : null}
    </li>
  )
}

/** `/mushak`: the Mushak-6.3 register and the VAT summary (`finance.mushak_view`, zone-scoped). */
export default function MushakPage() {
  const { t } = useTranslation('finance')
  const apiError = useApiError()
  const settings = useMushakSettings()
  const [f, setF] = useState<MushakFilters>({
    date_from: '',
    date_to: '',
    status: '',
    search: '',
    page: 1,
  })
  const [tab, setTab] = useState<'register' | 'summary'>('register')
  const q = useMushakRegister(f)
  const set = (patch: Partial<MushakFilters>) => setF((x) => ({ ...x, page: 1, ...patch }))
  return (
    <div className="grid gap-4">
      <PageHeader title={t('mushak.title')} subtitle={t('mushak.subtitle')} />
      {settings.data?.bin_pending ? (
        <p role="status" className="m-0 rounded-xl border border-warn p-3 text-sm">
          {t('mushak.binPending')}
        </p>
      ) : null}
      <div role="tablist" className="flex gap-2">
        {(['register', 'summary'] as const).map((k) => (
          <Button
            key={k}
            role="tab"
            aria-selected={tab === k}
            variant={tab === k ? 'default' : 'outline'}
            onClick={() => setTab(k)}
          >
            {t(`mushak.tab.${k}`)}
          </Button>
        ))}
      </div>
      <div className="grid gap-2 md:grid-cols-4">
        <TextField
          label={t('mushak.from')}
          type="date"
          value={f.date_from}
          onChange={(e) => set({ date_from: e.target.value })}
        />
        <TextField
          label={t('mushak.to')}
          type="date"
          value={f.date_to}
          onChange={(e) => set({ date_to: e.target.value })}
        />
        {tab === 'register' ? (
          <>
            <Field label={t('mushak.statusLabel')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={f.status}
                  onChange={(e) => set({ status: e.target.value })}
                >
                  <option value="">{t('mushak.all')}</option>
                  <option value="ISSUED">{t('mushak.status.ISSUED')}</option>
                  <option value="CANCELLED">{t('mushak.status.CANCELLED')}</option>
                </select>
              )}
            </Field>
            <TextField
              label={t('mushak.search')}
              value={f.search}
              onChange={(e) => set({ search: e.target.value })}
            />
          </>
        ) : null}
      </div>
      {tab === 'summary' ? (
        <Summary f={f} />
      ) : (
        <>
          <div className="flex gap-2">
            {(['csv', 'xlsx'] as const).map((as) => (
              <Button
                key={as}
                variant="outline"
                onClick={() =>
                  void downloadMushak(f, as).catch((e: unknown) => toast.error(apiError(e)))
                }
              >
                {t(`mushak.export.${as}`)}
              </Button>
            ))}
          </div>
          {q.isLoading ? (
            <LoadingState />
          ) : q.isError ? (
            <ErrorState onRetry={() => void q.refetch()} />
          ) : !q.data?.results.length ? (
            <EmptyState title={t('mushak.empty')} />
          ) : (
            <>
              <ul className="m-0 grid list-none gap-2 p-0">
                {q.data.results.map((m) => (
                  <Row key={m.id} m={m} />
                ))}
              </ul>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  disabled={f.page <= 1}
                  onClick={() => setF((x) => ({ ...x, page: x.page - 1 }))}
                >
                  {t('page.prev')}
                </Button>
                <Button
                  variant="outline"
                  disabled={!q.data.next}
                  onClick={() => setF((x) => ({ ...x, page: x.page + 1 }))}
                >
                  {t('page.next')}
                </Button>
              </div>
            </>
          )}
        </>
      )}
    </div>
  )
}

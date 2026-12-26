import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useZones } from '@/features/geo/api/geoApi'
import { RecordLink } from '@/shared/auth/RecordLink'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney, formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  downloadDuesCsv,
  invoicePdf,
  useCancelInvoice,
  useDues,
  useDuesSummary,
  useInvoices,
  useMockPay,
} from '../api/financeApi'
import { InvoiceChip } from '../components/InvoiceChips'
import type { DuesFilters, DuesTab, Invoice } from '../types'

type Tab = DuesTab | 'invoices'
const TABS: Tab[] = ['overdue', 'due_soon', 'invoices']

function Tile({ label, count, amount }: { label: string; count: number; amount: string }) {
  const lang = useLang()
  return (
    <div className="grid gap-0.5 rounded-xl border border-line bg-surface p-3">
      <span className="text-xs text-muted">{label}</span>
      <strong className="text-xl">{formatNumber(count, lang)}</strong>
      <span className="text-sm">{formatMoney(amount, lang)}</span>
    </div>
  )
}

function InvoiceRow({ inv }: { inv: Invoice }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const pay = useMockPay()
  const cancel = useCancelInvoice()
  const [asking, setAsking] = useState(false)
  const open = inv.status === 'UNPAID' || inv.status === 'PARTIAL'
  return (
    <li className="grid gap-1 rounded-xl border border-line bg-surface p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm font-semibold">{inv.invoice_no}</span>
        <span className="text-sm">{t(`kind.${inv.kind}`)}</span>
        <InvoiceChip status={inv.status} overdue={inv.is_overdue} />
        <strong className="ms-auto">{formatMoney(inv.total, lang)}</strong>
      </div>
      <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
        {inv.payer ? (
          <span>{lang === 'bn' ? inv.payer.name_bn : inv.payer.name_en || inv.payer.name_bn}</span>
        ) : null}
        {inv.registration_no ? <span>{inv.registration_no}</span> : null}
        {inv.application_no ? <span>{inv.application_no}</span> : null}
        <span>
          {t('invoice.due')}: {formatDate(inv.due_date, lang)}
        </span>
        {open ? (
          <span>
            {t('invoice.balance')}: {formatMoney(inv.balance, lang)}
          </span>
        ) : null}
      </div>
      <ul className="m-0 list-none p-0 text-xs">
        {inv.lines.map((l) => (
          <li key={l.code}>
            {lang === 'bn' ? l.description_bn : l.description_en} ·{' '}
            {formatMoney(l.line_total, lang)}
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          size="sm"
          className="min-h-11"
          onClick={() => void invoicePdf(inv.id).catch((e: unknown) => toast.error(apiError(e)))}
        >
          {t('invoice.pdf')}
        </Button>
        {open && inv.can_mock_pay ? (
          <Can perm="payment.record_counter">
            <Button
              size="sm"
              className="min-h-11"
              disabled={pay.isPending}
              onClick={() =>
                pay
                  .mutateAsync(inv.id)
                  .then(() => toast.success(t('invoice.paid')))
                  .catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('invoice.mockPay')}
            </Button>
          </Can>
        ) : null}
        {inv.status === 'UNPAID' ? (
          <Can perm="invoice.cancel">
            <Button
              variant="outline"
              size="sm"
              className="min-h-11"
              onClick={() => setAsking(true)}
            >
              {t('invoice.cancel')}
            </Button>
          </Can>
        ) : null}
      </div>
      <ConfirmDialog
        open={asking}
        title={t('invoice.cancelTitle', { no: inv.invoice_no })}
        requireReason
        destructive
        confirmLabel={t('invoice.cancel')}
        onCancel={() => setAsking(false)}
        onConfirm={(reason) => {
          setAsking(false)
          cancel
            .mutateAsync({ id: inv.id, reason })
            .then(() => toast.success(t('invoice.cancelled')))
            .catch((e: unknown) => toast.error(apiError(e)))
        }}
      />
    </li>
  )
}

/** `/revenue`: who is overdue, who falls due soon, and every invoice (`page.revenue`, zone-scoped). */
export default function RevenuePage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const zones = useZones()
  const [params] = useSearchParams()
  const asked = params.get('tab') as Tab | null // a link may name the tab (module landing page)
  const [tab, setTab] = useState<Tab>(asked && TABS.includes(asked) ? asked : 'overdue')
  const [draft, setDraft] = useState({ zone: '', capacity: '', search: '' })
  const [applied, setApplied] = useState(draft)
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState('')
  const filters: DuesFilters = {
    tab: tab === 'invoices' ? 'all' : tab,
    zone: applied.zone,
    capacity: applied.capacity,
    search: applied.search,
    page,
  }
  const summary = useDuesSummary()
  const dues = useDues(filters)
  const invoices = useInvoices({ status, kind: '', search: applied.search, page })
  const rows = dues.data?.results ?? []
  const active = tab === 'invoices' ? invoices : dues
  const total = active.data?.count ?? 0
  const s = summary.data
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('title')}
        subtitle={t('subtitle')}
        actions={
          tab !== 'invoices' ? (
            <Button
              variant="outline"
              className="min-h-11"
              onClick={() =>
                void downloadDuesCsv(filters).catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('export')}
            </Button>
          ) : null
        }
      />
      {s ? (
        <div className="grid gap-3 sm:grid-cols-3">
          <Tile label={t('tile.overdue')} count={s.overdue.count} amount={s.overdue.arrears} />
          <Tile label={t('tile.due_soon')} count={s.due_soon.count} amount={s.due_soon.arrears} />
          <Tile label={t('tile.all')} count={s.all.count} amount={s.all.arrears} />
        </div>
      ) : null}
      <div role="tablist" aria-label={t('title')} className="flex flex-wrap gap-2">
        {TABS.map((k) => (
          <button
            key={k}
            role="tab"
            aria-selected={tab === k}
            onClick={() => {
              setTab(k)
              setPage(1)
            }}
            className={`min-h-11 rounded-full border px-4 text-sm ${tab === k ? 'border-brand bg-brand text-white' : 'border-line bg-surface'}`}
          >
            {t(`tab.${k}`)}
          </button>
        ))}
      </div>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          setApplied(draft)
          setPage(1)
        }}
      >
        <TextField
          label={t('filter.search')}
          value={draft.search}
          autoComplete="off"
          onChange={(e) => setDraft({ ...draft, search: e.target.value })}
        />
        {tab !== 'invoices' ? (
          <>
            <Field label={t('filter.zone')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={draft.zone}
                  onChange={(e) => setDraft({ ...draft, zone: e.target.value })}
                >
                  <option value="">{t('filter.all')}</option>
                  {(zones.data ?? []).map((z) => (
                    <option key={z.id} value={z.code}>
                      {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={t('filter.capacity')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={draft.capacity}
                  onChange={(e) => setDraft({ ...draft, capacity: e.target.value })}
                >
                  <option value="">{t('filter.all')}</option>
                  <option value="2">{formatNumber(2, lang)}</option>
                  <option value="4">{formatNumber(4, lang)}</option>
                </select>
              )}
            </Field>
          </>
        ) : (
          <Field label={t('filter.status')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={status}
                onChange={(e) => {
                  setStatus(e.target.value)
                  setPage(1)
                }}
              >
                <option value="">{t('filter.all')}</option>
                {(['UNPAID', 'PARTIAL', 'PAID', 'CANCELLED'] as const).map((st) => (
                  <option key={st} value={st}>
                    {t(`invoice.status.${st}`)}
                  </option>
                ))}
              </select>
            )}
          </Field>
        )}
        <Button type="submit" className="min-h-11">
          {t('filter.apply')}
        </Button>
      </form>
      {active.isLoading ? (
        <LoadingState />
      ) : active.isError ? (
        <ErrorState message={apiError(active.error)} onRetry={() => void active.refetch()} />
      ) : total === 0 ? (
        <EmptyState title={t(`empty.${tab}`)} />
      ) : tab === 'invoices' ? (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('tab.invoices')}>
          {(invoices.data?.results ?? []).map((inv) => (
            <InvoiceRow key={inv.id} inv={inv} />
          ))}
        </ul>
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t(`tab.${tab}`)}>
          {rows.map((r) => (
            <li
              key={r.registration_id}
              className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3"
            >
              <RecordLink to={`/vehicles/${r.vehicle_id}`} className="font-semibold">
                {lang === 'bn' ? r.plate_no_bn : r.plate_no_en}
              </RecordLink>
              <span className="font-mono text-xs">{r.registration_no}</span>
              <span className="text-sm">{r.zone_code}</span>
              <span className="text-sm text-muted">
                {lang === 'bn' ? r.owner_name_bn : r.owner_name_en || r.owner_name_bn}
              </span>
              <span className="text-xs text-muted">{formatNumber(r.capacity, lang)}</span>
              {r.next_due_on ? (
                <span className="text-xs text-muted">
                  {t('invoice.due')}: {formatDate(r.next_due_on, lang)}
                </span>
              ) : null}
              <strong className="ms-auto text-bad">{formatMoney(r.arrears, lang)}</strong>
            </li>
          ))}
        </ul>
      )}
      {total > 20 ? (
        <div className="flex items-center gap-2">
          <Button variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            {t('page.prev')}
          </Button>
          <span className="text-sm">{formatNumber(page, lang)}</span>
          <Button variant="outline" disabled={!active.data?.next} onClick={() => setPage(page + 1)}>
            {t('page.next')}
          </Button>
        </div>
      ) : null}
    </div>
  )
}

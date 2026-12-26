import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { todayInDhaka } from '@/shared/i18n/today'
import {
  type ReconLine,
  useBatch,
  useBatches,
  useImportStatement,
  useResolveLine,
} from '../api/opsApi'

const CHANNELS = [
  'BKASH',
  'EKPAY',
  'JANATA',
  'DHAKA_BANK',
  'BRAC',
  'MTB',
  'COMMUNITY',
  'SHIMANTO',
  'DBBL_NEXUS',
]

function Line({ line }: { line: ReconLine }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const resolve = useResolveLine()
  const [note, setNote] = useState('')
  const [paymentNo, setPaymentNo] = useState('')
  const open =
    line.status !== 'MATCHED' && line.status !== 'OTHER_PAYEE' && line.resolution === 'NONE'
  const linkable =
    open && (line.status === 'MISSING_IN_SYSTEM' || line.status === 'AMOUNT_MISMATCH')
  const send = (action: 'link' | 'explain') =>
    void resolve
      .mutateAsync({
        id: line.id,
        action,
        note,
        ...(action === 'link' ? { payment_no: paymentNo } : {}),
      })
      .then(() => toast.success(t(action === 'link' ? 'recon.linked' : 'recon.explained')))
      .catch((e: unknown) => toast.error(apiError(e)))
  return (
    <li
      className="grid gap-2 rounded-xl border border-line bg-surface p-3"
      data-testid="recon-line"
    >
      <div className="flex flex-wrap justify-between gap-2 text-sm">
        <span className="font-mono">{line.txn_id || '—'}</span>
        <span>{formatMoney(line.amount, lang)}</span>
      </div>
      <p className="m-0 text-sm">
        {t(`recon.line.${line.status}`)}
        {line.payment_no ? ` · ${line.payment_no}` : ''}
        {line.status === 'AMOUNT_MISMATCH' && line.payment_amount
          ? ` · ${t('recon.ours', { amount: formatMoney(line.payment_amount, lang) })}`
          : ''}
        {line.resolution !== 'NONE' ? ` · ${t(`recon.resolution.${line.resolution}`)}` : ''}
        {line.note ? ` · ${line.note}` : ''}
      </p>
      {open ? (
        <div className="flex flex-wrap items-end gap-2">
          <TextField
            label={t('recon.note')}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <Button
            variant="outline"
            className="min-h-11"
            disabled={resolve.isPending || !note.trim()}
            onClick={() => send('explain')}
          >
            {t('recon.explain')}
          </Button>
          {linkable ? (
            <>
              <TextField
                label={t('recon.paymentNo')}
                value={paymentNo}
                dir="ltr"
                onChange={(e) => setPaymentNo(e.target.value)}
              />
              <Button
                variant="outline"
                className="min-h-11"
                disabled={resolve.isPending || !paymentNo.trim()}
                onClick={() => send('link')}
              >
                {t('recon.link')}
              </Button>
            </>
          ) : null}
        </div>
      ) : null}
    </li>
  )
}

function Detail({ id }: { id: string }) {
  const { t } = useTranslation('finance')
  const q = useBatch(id)
  if (q.isLoading) return <LoadingState />
  if (!q.data) return null
  return (
    <section className="grid gap-3" aria-label={t('recon.lines')}>
      <p className="m-0 text-sm">
        {t('recon.unresolved', { n: q.data.unresolved })} · {t(`recon.status.${q.data.status}`)}
      </p>
      <ul className="m-0 grid list-none gap-2 p-0">
        {q.data.lines.map((l) => (
          <Line key={l.id} line={l} />
        ))}
      </ul>
    </section>
  )
}

/** Statement reconciliation (W3.2): import a channel statement, see what matched, work the rest. */
export default function ReconciliationPage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const batches = useBatches(page)
  const importer = useImportStatement()
  const [form, setForm] = useState({
    channel: 'BKASH',
    statement_date: todayInDhaka(),
  })
  const [open, setOpen] = useState<string | null>(null)
  const upload = async (file: File | undefined) => {
    if (!file) return
    try {
      const batch = await importer.mutateAsync({ ...form, csv: await file.text() })
      setOpen(batch.id)
      toast.success(t('recon.imported'))
    } catch (e) {
      toast.error(apiError(e))
    }
  }
  return (
    <div className="grid gap-4">
      <PageHeader title={t('recon.title')} subtitle={t('recon.subtitle')} />
      <section className="grid gap-3 rounded-2xl border border-line bg-surface p-4 sm:grid-cols-3">
        <label className="grid gap-1 text-sm">
          {t('recon.channel')}
          <select
            className={selectClass}
            value={form.channel}
            onChange={(e) => setForm({ ...form, channel: e.target.value })}
          >
            {CHANNELS.map((c) => (
              <option key={c} value={c}>
                {t(`pay.channel.${c}`)}
              </option>
            ))}
          </select>
        </label>
        <TextField
          label={t('recon.date')}
          type="date"
          value={form.statement_date}
          onChange={(e) => setForm({ ...form, statement_date: e.target.value })}
        />
        <Field label={t('recon.file')}>
          {(id) => (
            <input
              id={id}
              type="file"
              accept=".csv,text/csv"
              disabled={importer.isPending}
              onChange={(e) => {
                const input = e.target
                // emptied afterwards: the corrected file usually has the same name, and choosing
                // the same name again is no change to the browser
                void upload(input.files?.[0]).finally(() => {
                  input.value = ''
                })
              }}
            />
          )}
        </Field>
      </section>
      {batches.isLoading ? (
        <LoadingState />
      ) : (batches.data?.results ?? []).length === 0 ? (
        <EmptyState title={t('recon.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('recon.batches')}>
          {(batches.data?.results ?? []).map((b) => (
            <li key={b.id} className="grid gap-2 rounded-2xl border border-line bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong>
                  {t(`pay.channel.${b.channel}`, { defaultValue: b.channel })} ·{' '}
                  {formatDate(b.statement_date, lang)}
                </strong>
                <span className="rounded-full bg-soft px-3 py-1 text-sm">
                  {t(`recon.status.${b.status}`)}
                </span>
              </div>
              <p className="m-0 text-sm">
                {Object.entries(b.counts)
                  .map(([k, n]) => `${t(`recon.line.${k}`)}: ${formatNumber(n, lang)}`)
                  .join(' · ')}
              </p>
              <Button
                variant="outline"
                size="sm"
                className="min-h-11 justify-self-start"
                onClick={() => setOpen(open === b.id ? null : b.id)}
              >
                {open === b.id ? t('recon.hide') : t('recon.show')}
              </Button>
              {open === b.id ? <Detail id={b.id} /> : null}
            </li>
          ))}
        </ul>
      )}
      <Pager total={batches.data?.count ?? 0} page={page} onPageChange={setPage} />
    </div>
  )
}

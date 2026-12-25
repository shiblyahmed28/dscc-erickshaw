import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'
import { useZones } from '@/features/geo/api/geoApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { useAccess } from '@/shared/auth/useAccess'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { Tabs, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { formatDate, formatNumber, pickLang, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  EMPTY_FILTERS,
  PAGE_SIZE,
  useApplications,
  useDrafts,
  useMarkLegacy,
  useSellForm,
  useStartDraft,
  useWithdrawDraft,
  type ApplicationFilters,
  type FormType,
  type PayOrderBody,
  type SellBody,
} from '../api/applicationApi'
import { FlagChips } from '../components/Messages'
import { APPLICATION_STATES, dueOn, STATE_VARIANT, stateLabelKey } from '../states'
import { STEP_ORDER, type ApplicationRow, type BasicDetails, type Draft } from '../types'

const VARIANT = STATE_VARIANT
const col = createColumns<ApplicationRow>()
const STATES = APPLICATION_STATES.filter((x) => x !== 'DRAFT')
const FLAGS = [
  'DUPLICATE_CHASSIS',
  'DUPLICATE_MOTOR',
  'OVER_NID_LIMIT',
  'HUB_UNAVAILABLE',
  'NID_UNVERIFIED',
  'QUOTA_FULL',
  'MISSING_FITNESS',
]

type SaleMode = 'COUNTER' | 'PAY_ORDER' | 'LEGACY'
const EMPTY_BASIC: BasicDetails = { name_bn: '', name_en: '', mobile: '', email: '' }

/** W5.2: sell the form. The counter takes the fee (cash with the paper receipt number, or a pay
 * order) and the application number is issued; an officer with `form.mark_legacy_paid` may instead
 * mark a paper form sold before the system (remark required). Form-1 opens next. */
/** The kinds an officer can look for: registrations and every service after one. */
const LISTED_TYPES = [
  'NEW',
  'REGULARISE',
  'TRANSFER',
  'DRIVER_CHANGE',
  'OWNER_CHANGE',
  'VEHICLE_CHANGE',
  'FITNESS_RENEWAL',
  'DUPLICATE_PLATE',
  'DUPLICATE_BLUE_BOOK',
  'CANCEL',
] as const

function NewApplicationDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation('applications')
  const apiError = useApiError()
  const navigate = useNavigate()
  const access = useAccess()
  const start = useStartDraft()
  const sell = useSellForm()
  const legacy = useMarkLegacy()
  const withdraw = useWithdrawDraft()
  const [type, setType] = useState<FormType>('NEW')
  const [mode, setMode] = useState<SaleMode>('COUNTER')
  const [basic, setBasic] = useState<BasicDetails>(EMPTY_BASIC)
  const [receiptNo, setReceiptNo] = useState('')
  const [order, setOrder] = useState<PayOrderBody>({
    order_no: '',
    bank_name: '',
    bank_branch: '',
    order_date: '',
  })
  const [remark, setRemark] = useState('')
  const modes: SaleMode[] = access.has('form.mark_legacy_paid')
    ? ['COUNTER', 'PAY_ORDER', 'LEGACY']
    : ['COUNTER', 'PAY_ORDER']
  const busy = start.isPending || sell.isPending || legacy.isPending || withdraw.isPending
  const setField = (k: keyof BasicDetails, v: string) => setBasic((b) => ({ ...b, [k]: v }))

  const done = (id: string) => {
    toast.success(t('new.bought'))
    onClose()
    void navigate(`/applications/drafts/${id}/owner`)
  }
  const go = async () => {
    try {
      if (mode === 'LEGACY') {
        done((await legacy.mutateAsync({ type, basic, remark })).id)
        return
      }
      const draft = await start.mutateAsync({ type, basic })
      try {
        const body: SellBody =
          mode === 'COUNTER'
            ? { method: 'COUNTER', receipt_no: receiptNo }
            : { method: 'PAY_ORDER', pay_order: order }
        await sell.mutateAsync({ id: draft.id, body })
      } catch (e) {
        // nothing was paid: do not leave an unpaid draft behind
        await withdraw
          .mutateAsync({ id: draft.id, reason: t('new.notSold') })
          .catch(() => undefined)
        throw e
      }
      done(draft.id)
    } catch (e) {
      toast.error(apiError(e))
    }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{t('new.title')}</DialogTitle>
          <DialogDescription>{t('new.type')}</DialogDescription>
        </DialogHeader>
        <div role="radiogroup" aria-label={t('new.type')} className="grid gap-2">
          {(['NEW', 'REGULARISE'] as const).map((k) => (
            <label
              key={k}
              className={`grid cursor-pointer gap-0.5 rounded-xl border p-3 ${type === k ? 'border-brand bg-soft' : 'border-line'}`}
            >
              <span className="flex items-center gap-2 font-semibold">
                <input type="radio" name="type" checked={type === k} onChange={() => setType(k)} />
                {t(`new.${k}`)}
              </span>
              <span className="ps-6 text-xs text-muted">{t(`new.${k}_hint`)}</span>
            </label>
          ))}
        </div>
        <fieldset className="grid gap-2 border-0 p-0">
          <legend className="mb-1 text-sm font-semibold">{t('new.basic')}</legend>
          <TextField
            label={t('new.nameBn')}
            lang="bn"
            value={basic.name_bn}
            onChange={(e) => setField('name_bn', e.target.value)}
          />
          <TextField
            label={t('new.nameEn')}
            value={basic.name_en}
            onChange={(e) => setField('name_en', e.target.value)}
          />
          <TextField
            label={t('new.mobile')}
            inputMode="tel"
            value={basic.mobile}
            onChange={(e) => setField('mobile', e.target.value)}
          />
          <TextField
            label={t('new.email')}
            type="email"
            value={basic.email}
            onChange={(e) => setField('email', e.target.value)}
          />
        </fieldset>
        <div role="radiogroup" aria-label={t('new.method')} className="flex flex-wrap gap-2">
          {modes.map((m) => (
            <label
              key={m}
              className={`flex cursor-pointer items-center gap-2 rounded-xl border px-3 py-2 text-sm ${mode === m ? 'border-brand bg-soft' : 'border-line'}`}
            >
              <input type="radio" name="method" checked={mode === m} onChange={() => setMode(m)} />
              {t(`new.method_${m}`)}
            </label>
          ))}
        </div>
        {mode === 'COUNTER' ? (
          <TextField
            label={t('new.receiptNo')}
            value={receiptNo}
            onChange={(e) => setReceiptNo(e.target.value)}
          />
        ) : null}
        {mode === 'PAY_ORDER' ? (
          <div className="grid gap-2 sm:grid-cols-2">
            <TextField
              label={t('new.orderNo')}
              value={order.order_no}
              onChange={(e) => setOrder((o) => ({ ...o, order_no: e.target.value }))}
            />
            <TextField
              label={t('new.orderDate')}
              type="date"
              value={order.order_date}
              onChange={(e) => setOrder((o) => ({ ...o, order_date: e.target.value }))}
            />
            <TextField
              label={t('new.bankName')}
              value={order.bank_name}
              onChange={(e) => setOrder((o) => ({ ...o, bank_name: e.target.value }))}
            />
            <TextField
              label={t('new.bankBranch')}
              value={order.bank_branch}
              onChange={(e) => setOrder((o) => ({ ...o, bank_branch: e.target.value }))}
            />
          </div>
        ) : null}
        {mode === 'LEGACY' ? (
          <div className="grid gap-1">
            <TextField
              label={t('new.remark')}
              hint={t('new.legacyHint')}
              value={remark}
              onChange={(e) => setRemark(e.target.value)}
            />
          </div>
        ) : null}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t('new.cancel')}
          </Button>
          <Button onClick={() => void go()} disabled={busy}>
            {mode === 'LEGACY' ? t('new.markLegacy') : t('new.start')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function DraftsList() {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const drafts = useDrafts()
  const withdraw = useWithdrawDraft()
  const [discarding, setDiscarding] = useState<Draft | null>(null)
  if (drafts.isError)
    return <ErrorState message={apiError(drafts.error)} onRetry={() => void drafts.refetch()} />
  if (!drafts.data || drafts.data.length === 0) return <EmptyState title={t('list.drafts.empty')} />
  return (
    <>
      <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('list.tabs.drafts')}>
        {drafts.data.map((d) => {
          const done = STEP_ORDER.filter((s) => d.steps[s]?.valid).length
          const owner = d.form_data.owner?.summary as
            { name_bn: string; name_en: string } | undefined
          return (
            <li
              key={d.id}
              className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3"
            >
              <strong>{d.application_no || '—'}</strong>
              <StatusChip variant="neutral">{t(`type.${d.type}`)}</StatusChip>
              <span className="text-sm">
                {owner ? (lang === 'bn' ? owner.name_bn : owner.name_en || owner.name_bn) : '—'}
              </span>
              <span className="text-xs text-muted">
                {t('list.drafts.step', {
                  n: formatNumber(done, lang),
                  total: formatNumber(STEP_ORDER.length, lang),
                })}{' '}
                · {t('list.drafts.updated')} {formatDate(d.updated_at, lang)}
              </span>
              <span className="ms-auto flex gap-2">
                <Button asChild size="sm">
                  <Link to={`/applications/drafts/${d.id}`}>{t('list.drafts.continue')}</Link>
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setDiscarding(d)}>
                  {t('list.drafts.discard')}
                </Button>
              </span>
            </li>
          )
        })}
      </ul>
      {discarding ? (
        <ConfirmDialog
          open
          requireReason
          title={t('list.drafts.discardTitle')}
          confirmLabel={t('list.drafts.discard')}
          destructive
          onCancel={() => setDiscarding(null)}
          onConfirm={(reason) => {
            const id = discarding.id
            setDiscarding(null)
            withdraw
              .mutateAsync({ id, reason })
              .then(() => toast.success(t('list.drafts.discarded')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      ) : null}
    </>
  )
}

export default function ApplicationsPage() {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const access = useAccess()
  const zones = useZones(access.hasAny('page.map', 'page.settings'))
  const [tab, setTab] = useState<'all' | 'drafts'>('all')
  const [newOpen, setNewOpen] = useState(false)
  const [filters, setFilters] = useState<ApplicationFilters>(EMPTY_FILTERS)
  const [draft, setDraft] = useState<ApplicationFilters>(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const q = useApplications(filters, page)
  const canCreate = access.hasAny('application.create_counter')

  const apply = (e: FormEvent) => {
    e.preventDefault()
    setFilters(draft)
    setPage(1)
  }

  const columns = col.columns([
    col.display({
      id: 'no',
      header: t('list.columns.no'),
      cell: ({ row }) => (
        <Link to={`/applications/${row.original.id}`} className="font-semibold">
          {row.original.application_no || t('list.noNumber')}
        </Link>
      ),
    }),
    col.display({
      id: 'type',
      header: t('list.columns.type'),
      cell: ({ row }) => t(`type.${row.original.type}`),
    }),
    col.display({
      id: 'owner',
      header: t('list.columns.owner'),
      cell: ({ row }) =>
        pickLang(row.original as unknown as Record<string, unknown>, 'owner_name', lang) || '—',
    }),
    col.display({
      id: 'chassis',
      header: t('list.columns.chassis'),
      cell: ({ row }) => (
        <span dir="ltr" className="font-mono">
          {row.original.chassis_no || '—'}
        </span>
      ),
    }),
    col.display({
      id: 'zone',
      header: t('list.columns.zone'),
      cell: ({ row }) =>
        row.original.op_zone_code ? (
          <span className="inline-flex items-center gap-1.5">
            <span
              aria-hidden
              className="size-3.5 rounded-full border border-line"
              style={{ backgroundColor: row.original.colour_hex ?? 'transparent' }}
            />
            {formatZone(row.original.op_zone_code, lang)}
          </span>
        ) : (
          '—'
        ),
    }),
    col.display({
      id: 'state',
      header: t('list.columns.state'),
      cell: ({ row }) => (
        <StatusChip variant={VARIANT[row.original.state]}>
          {t(stateLabelKey(row.original))}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'flags',
      header: t('list.columns.flags'),
      cell: ({ row }) => <FlagChips flags={row.original.flags} />,
    }),
    col.display({
      id: 'sla',
      header: t('list.columns.sla'),
      cell: ({ row }) =>
        dueOn(row.original) ? formatDate(dueOn(row.original) as string, lang) : '—',
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('list.title')}
        subtitle={t('list.subtitle')}
        actions={
          <div className="flex flex-wrap gap-2">
            <Can perm="form.mark_legacy_paid">
              <Button asChild variant="outline">
                <Link to="/applications/forms-outside-system">{t('list.outside')}</Link>
              </Button>
            </Can>
            <Can perm="application.create_counter">
              <Button onClick={() => setNewOpen(true)}>{t('list.new')}</Button>
            </Can>
          </div>
        }
      />
      {canCreate ? (
        <Tabs value={tab} onValueChange={(v) => setTab(v as 'all' | 'drafts')}>
          <TabsList>
            <TabsTrigger value="all">{t('list.tabs.all')}</TabsTrigger>
            <TabsTrigger value="drafts">{t('list.tabs.drafts')}</TabsTrigger>
          </TabsList>
        </Tabs>
      ) : null}
      {tab === 'drafts' && canCreate ? (
        <DraftsList />
      ) : (
        <>
          <form
            onSubmit={apply}
            className="grid items-end gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-[2fr_1fr_1fr_1fr_1fr_auto]"
          >
            <TextField
              label={t('list.search')}
              value={draft.q}
              autoComplete="off"
              onChange={(e) => setDraft({ ...draft, q: e.target.value })}
            />
            <Field label={t('list.state')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={draft.state}
                  onChange={(e) => setDraft({ ...draft, state: e.target.value })}
                >
                  <option value="">{t('list.all')}</option>
                  {STATES.map((s) => (
                    <option key={s} value={s}>
                      {t(`state.${s}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={t('list.type')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={draft.type}
                  onChange={(e) => setDraft({ ...draft, type: e.target.value })}
                >
                  <option value="">{t('list.all')}</option>
                  {LISTED_TYPES.map((k) => (
                    <option key={k} value={k}>
                      {t(`type.${k}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={t('list.zone')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={draft.zone}
                  onChange={(e) => setDraft({ ...draft, zone: e.target.value })}
                >
                  <option value="">{t('list.all')}</option>
                  {(zones.data ?? []).map((z) => (
                    <option key={z.id} value={z.id}>
                      {z.code}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={t('list.flag')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={draft.flags}
                  onChange={(e) => setDraft({ ...draft, flags: e.target.value })}
                >
                  <option value="">{t('list.all')}</option>
                  {FLAGS.map((f) => (
                    <option key={f} value={f}>
                      {t(`flag.${f}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Button type="submit">{t('list.searchButton')}</Button>
          </form>
          {q.isError ? (
            <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
          ) : (
            <DataTable
              caption={t('list.title')}
              columns={columns}
              data={q.data?.results ?? []}
              getRowId={(r) => r.id}
              isLoading={q.isLoading}
              emptyTitle={t('list.empty')}
              onRowClick={(r) => void navigate(`/applications/${r.id}`)}
              page={page}
              pageSize={PAGE_SIZE}
              total={q.data?.count ?? 0}
              onPageChange={setPage}
            />
          )}
        </>
      )}
      <NewApplicationDialog open={newOpen} onClose={() => setNewOpen(false)} />
    </div>
  )
}

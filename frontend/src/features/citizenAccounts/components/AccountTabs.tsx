import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { AuditDiff } from '@/features/audit/components/AuditDiff'
import { useApiError } from '@/shared/api/useApiError'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { StatusChip } from '@/shared/components/StatusChip'
import { TabsContent } from '@/shared/components/ui/tabs'
import { formatDate, formatDateTime, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { PAGE_SIZE, useTab, type AccountDetail, type TabKey } from '../api/citizenAccountsApi'

interface Col<T> {
  id: string
  header: string
  cell: (row: T) => ReactNode
}

/** One tab's paged table; it reads its rows only while its tab is open (a closed tab renders
 * nothing, so nothing is fetched). */
function TabTable<T extends { id: string | number }>({
  accountId,
  tab,
  columns,
  title,
  aside,
}: {
  accountId: string
  tab: TabKey
  columns: Col<T>[]
  title: string
  aside?: (extra: Record<string, string | number> | undefined) => ReactNode
}) {
  const { t } = useTranslation('iam')
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const q = useTab<T>(accountId, tab, page, true)
  const col = createColumns<T>()
  const defs = col.columns(
    columns.map((c) =>
      col.display({ id: c.id, header: c.header, cell: ({ row }) => c.cell(row.original) }),
    ),
  )
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  return (
    <div className="grid gap-3">
      {aside ? aside(q.data?.dues) : null}
      <DataTable
        caption={title}
        columns={defs}
        data={q.data?.results ?? []}
        getRowId={(r) => String(r.id)}
        isLoading={q.isLoading}
        page={page}
        pageSize={PAGE_SIZE}
        total={q.data?.count ?? 0}
        onPageChange={setPage}
        emptyTitle={t('citizenAccounts.tabEmpty')}
      />
    </div>
  )
}

interface ApplicationRow {
  id: string
  application_no: string
  type: string
  state: string
  current_step: string
  current_step_bn: string
  current_step_en: string
  created_at: string
  submitted_at: string | null
  created_by: 'CITIZEN' | 'COUNTER'
  link: string
}
interface LicenceRow {
  id: string
  licence_no: string
  kind: string
  status: string
  valid_until: string | null
}
interface VehicleRow {
  id: string
  chassis_no: string
  status: string
  relation: 'OWNER' | 'DRIVER'
  link: string
}
interface InvoiceRow {
  id: string
  invoice_no: string
  kind: string
  status: string
  total: string
  issue_date: string
  due_date: string
}
interface PaymentRow {
  id: string
  payment_no: string
  invoice_no: string
  channel: string
  status: string
  amount: string
  paid_at: string | null
}
interface CaseRow {
  id: string
  case_no: string
  status: string
  offence: string
  offence_bn: string
  fine_amount: string
  filed_at: string
}
interface MessageRow {
  id: string
  event_code: string
  event_bn: string
  event_en: string
  channel: string
  status: string
  subject: string
  to: string
  created_at: string
}
interface SmsRow {
  id: number
  event_code: string
  status: string
  to: string
  text: string
  is_otp: boolean
  created_at: string
}
interface HistoryRow {
  id: number
  at: string
  actor: string
  action: string
  entity: string
  before: Record<string, unknown> | null
  after: Record<string, unknown> | null
}

/** The seven tabs of an account's profile (the first, identity, is the page itself). */
export function AccountTabs({ account }: { account: AccountDetail }) {
  const { t } = useTranslation([
    'iam',
    'applications',
    'licences',
    'fleet',
    'finance',
    'common',
    'notify',
    'audit',
  ])
  const lang = useLang()
  const id = account.id
  /** The word the other pages use for a code; the code itself when there is none. */
  const label = (group: string, code: string) =>
    code ? t(`${group}.${code}`, { defaultValue: code }) : '—'
  const when = (v: string | null) => (v ? formatDateTime(v, lang) : '—')
  return (
    <>
      <TabsContent value="applications" className="pt-3">
        <TabTable<ApplicationRow>
          accountId={id}
          tab="applications"
          title={t('citizenAccounts.tabs.applications')}
          columns={[
            {
              id: 'no',
              header: t('citizenAccounts.apps.number'),
              cell: (r) => (
                <Link to={r.link} className="font-semibold">
                  {r.application_no || '—'}
                </Link>
              ),
            },
            {
              id: 'type',
              header: t('citizenAccounts.apps.type'),
              cell: (r) => label('applications:type', r.type),
            },
            {
              id: 'state',
              header: t('citizenAccounts.apps.state'),
              cell: (r) => label('applications:state', r.state),
            },
            {
              id: 'step',
              header: t('citizenAccounts.apps.step'),
              cell: (r) => (lang === 'bn' ? r.current_step_bn : r.current_step_en) || '—',
            },
            {
              id: 'by',
              header: t('citizenAccounts.apps.by'),
              cell: (r) => t(`citizenAccounts.by.${r.created_by}`),
            },
            {
              id: 'created',
              header: t('citizenAccounts.apps.created'),
              cell: (r) => when(r.created_at),
            },
          ]}
        />
      </TabsContent>
      <TabsContent value="assets" className="grid gap-6 pt-3">
        <section aria-label={t('citizenAccounts.assets.licences')} className="grid gap-2">
          <h3 className="m-0 text-base">{t('citizenAccounts.assets.licences')}</h3>
          <TabTable<LicenceRow>
            accountId={id}
            tab="licences"
            title={t('citizenAccounts.assets.licences')}
            columns={[
              { id: 'no', header: t('citizenAccounts.assets.number'), cell: (r) => r.licence_no },
              {
                id: 'kind',
                header: t('citizenAccounts.assets.kind'),
                cell: (r) => label('licences:kinds', r.kind),
              },
              {
                id: 'status',
                header: t('citizenAccounts.assets.status'),
                cell: (r) => label('licences:statuses', r.status),
              },
              {
                id: 'until',
                header: t('citizenAccounts.assets.validUntil'),
                cell: (r) => (r.valid_until ? formatDate(r.valid_until, lang) : '—'),
              },
            ]}
          />
        </section>
        <section aria-label={t('citizenAccounts.assets.vehicles')} className="grid gap-2">
          <h3 className="m-0 text-base">{t('citizenAccounts.assets.vehicles')}</h3>
          <TabTable<VehicleRow>
            accountId={id}
            tab="vehicles"
            title={t('citizenAccounts.assets.vehicles')}
            columns={[
              {
                id: 'chassis',
                header: t('citizenAccounts.assets.chassis'),
                cell: (r) => (
                  <Link to={r.link} className="font-semibold">
                    {r.chassis_no}
                  </Link>
                ),
              },
              {
                id: 'relation',
                header: t('citizenAccounts.assets.relation'),
                cell: (r) => t(`citizenAccounts.relation.${r.relation}`),
              },
              {
                id: 'status',
                header: t('citizenAccounts.assets.status'),
                cell: (r) => label('fleet:vehicles.status', r.status),
              },
            ]}
          />
        </section>
      </TabsContent>
      <TabsContent value="payments" className="grid gap-6 pt-3">
        <section aria-label={t('citizenAccounts.pay.invoices')} className="grid gap-2">
          <h3 className="m-0 text-base">{t('citizenAccounts.pay.invoices')}</h3>
          <TabTable<InvoiceRow>
            accountId={id}
            tab="invoices"
            title={t('citizenAccounts.pay.invoices')}
            aside={(dues) =>
              dues ? (
                <p className="m-0 text-sm text-muted">
                  {t('citizenAccounts.pay.dues', {
                    open: formatNumber(Number(dues.open_invoices ?? 0), lang),
                    arrears: formatMoney(Number(dues.arrears ?? 0), lang),
                  })}
                </p>
              ) : null
            }
            columns={[
              { id: 'no', header: t('citizenAccounts.pay.invoiceNo'), cell: (r) => r.invoice_no },
              {
                id: 'kind',
                header: t('citizenAccounts.pay.kind'),
                cell: (r) => label('iam:citizenAccounts.pay.kinds', r.kind),
              },
              {
                id: 'status',
                header: t('citizenAccounts.pay.status'),
                cell: (r) => label('finance:invoice.status', r.status),
              },
              {
                id: 'total',
                header: t('citizenAccounts.pay.total'),
                cell: (r) => formatMoney(Number(r.total), lang),
              },
              {
                id: 'due',
                header: t('citizenAccounts.pay.due'),
                cell: (r) => formatDate(r.due_date, lang),
              },
            ]}
          />
        </section>
        <section aria-label={t('citizenAccounts.pay.payments')} className="grid gap-2">
          <h3 className="m-0 text-base">{t('citizenAccounts.pay.payments')}</h3>
          <TabTable<PaymentRow>
            accountId={id}
            tab="payments"
            title={t('citizenAccounts.pay.payments')}
            columns={[
              { id: 'no', header: t('citizenAccounts.pay.paymentNo'), cell: (r) => r.payment_no },
              {
                id: 'invoice',
                header: t('citizenAccounts.pay.invoiceNo'),
                cell: (r) => r.invoice_no,
              },
              {
                id: 'channel',
                header: t('citizenAccounts.pay.channel'),
                cell: (r) => label('finance:pay.channel', r.channel),
              },
              {
                id: 'status',
                header: t('citizenAccounts.pay.status'),
                cell: (r) => label('finance:pay.status', r.status),
              },
              {
                id: 'amount',
                header: t('citizenAccounts.pay.amount'),
                cell: (r) => formatMoney(Number(r.amount), lang),
              },
              { id: 'paid', header: t('citizenAccounts.pay.paidAt'), cell: (r) => when(r.paid_at) },
            ]}
          />
        </section>
      </TabsContent>
      <TabsContent value="cases" className="pt-3">
        <TabTable<CaseRow>
          accountId={id}
          tab="cases"
          title={t('citizenAccounts.tabs.cases')}
          columns={[
            { id: 'no', header: t('citizenAccounts.cases.number'), cell: (r) => r.case_no },
            {
              id: 'offence',
              header: t('citizenAccounts.cases.offence'),
              cell: (r) => (lang === 'bn' ? r.offence_bn || r.offence : r.offence || r.offence_bn),
            },
            {
              id: 'status',
              header: t('citizenAccounts.cases.status'),
              cell: (r) => label('common:enforcement.statuses', r.status),
            },
            {
              id: 'fine',
              header: t('citizenAccounts.cases.fine'),
              cell: (r) => formatMoney(Number(r.fine_amount), lang),
            },
            {
              id: 'filed',
              header: t('citizenAccounts.cases.filed'),
              cell: (r) => when(r.filed_at),
            },
          ]}
        />
      </TabsContent>
      <TabsContent value="notifications" className="grid gap-6 pt-3">
        <section aria-label={t('citizenAccounts.notes.messages')} className="grid gap-2">
          <h3 className="m-0 text-base">{t('citizenAccounts.notes.messages')}</h3>
          <TabTable<MessageRow>
            accountId={id}
            tab="messages"
            title={t('citizenAccounts.notes.messages')}
            columns={[
              {
                id: 'when',
                header: t('citizenAccounts.notes.when'),
                cell: (r) => when(r.created_at),
              },
              {
                id: 'event',
                header: t('citizenAccounts.notes.event'),
                cell: (r) => (lang === 'bn' ? r.event_bn : r.event_en),
              },
              {
                id: 'channel',
                header: t('citizenAccounts.notes.channel'),
                cell: (r) => label('notify:channel', r.channel),
              },
              { id: 'to', header: t('citizenAccounts.notes.to'), cell: (r) => r.to || '—' },
              {
                id: 'status',
                header: t('citizenAccounts.notes.status'),
                cell: (r) => label('notify:status', r.status),
              },
            ]}
          />
        </section>
        <section aria-label={t('citizenAccounts.notes.sms')} className="grid gap-2">
          <h3 className="m-0 text-base">{t('citizenAccounts.notes.sms')}</h3>
          <TabTable<SmsRow>
            accountId={id}
            tab="sms"
            title={t('citizenAccounts.notes.sms')}
            columns={[
              {
                id: 'when',
                header: t('citizenAccounts.notes.when'),
                cell: (r) => when(r.created_at),
              },
              { id: 'to', header: t('citizenAccounts.notes.to'), cell: (r) => r.to },
              {
                id: 'text',
                header: t('citizenAccounts.notes.text'),
                cell: (r) =>
                  r.is_otp ? (
                    <StatusChip variant="neutral">
                      {t('citizenAccounts.notes.otpHidden')}
                    </StatusChip>
                  ) : (
                    r.text
                  ),
              },
              {
                id: 'status',
                header: t('citizenAccounts.notes.status'),
                cell: (r) => label('notify:smsLog.status', r.status),
              },
            ]}
          />
        </section>
      </TabsContent>
      <TabsContent value="history" className="pt-3">
        <TabTable<HistoryRow>
          accountId={id}
          tab="history"
          title={t('citizenAccounts.tabs.history')}
          columns={[
            { id: 'at', header: t('citizenAccounts.history.at'), cell: (r) => when(r.at) },
            {
              id: 'actor',
              header: t('citizenAccounts.history.actor'),
              cell: (r) => r.actor || '—',
            },
            {
              id: 'action',
              header: t('citizenAccounts.history.action'),
              cell: (r) =>
                t(`iam:citizenAccounts.history.actions.${r.action}`, {
                  defaultValue: label('audit:action', r.action),
                }),
            },
            {
              id: 'changes',
              header: t('citizenAccounts.history.changes'),
              cell: (r) => (
                <details>
                  <summary className="min-h-11 cursor-pointer content-center">
                    {t('citizenAccounts.history.show')}
                  </summary>
                  <AuditDiff before={r.before} after={r.after} />
                </details>
              ),
            },
          ]}
        />
      </TabsContent>
    </>
  )
}

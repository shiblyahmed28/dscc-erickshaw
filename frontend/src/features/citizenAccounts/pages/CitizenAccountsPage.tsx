import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import {
  downloadAccountsCsv,
  EMPTY_FILTERS,
  PAGE_SIZE,
  useAccounts,
  type AccountFilters,
  type AccountSummary,
} from '../api/citizenAccountsApi'

const col = createColumns<AccountSummary>()

/** Citizen accounts (X9.3): find the account made at /citizen/ by name, mobile, e-mail, NID,
 * application, registration or licence number. The NID is typed here and travels in a POST body,
 * never in the address. */
export default function CitizenAccountsPage() {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const [filters, setFilters] = useState<AccountFilters>(EMPTY_FILTERS)
  const [draft, setDraft] = useState<AccountFilters>(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const [exportError, setExportError] = useState<string | null>(null)
  const q = useAccounts(filters, page)

  const apply = (e: FormEvent) => {
    e.preventDefault()
    setFilters(draft)
    setPage(1)
  }

  const columns = col.columns([
    col.display({
      id: 'name',
      header: t('citizenAccounts.columns.name'),
      cell: ({ row }) => (
        <Link to={`/citizen-accounts/${row.original.id}`} className="font-semibold">
          {pickLang(row.original as unknown as Record<string, unknown>, 'name', lang) || '—'}
        </Link>
      ),
    }),
    col.display({
      id: 'mobile',
      header: t('citizenAccounts.columns.mobile'),
      cell: ({ row }) => row.original.mobile || '—',
    }),
    col.display({
      id: 'email',
      header: t('citizenAccounts.columns.email'),
      cell: ({ row }) => row.original.email || '—',
    }),
    col.display({
      id: 'status',
      header: t('citizenAccounts.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.is_active ? 'good' : 'critical'}>
          {t(
            row.original.is_active
              ? 'citizenAccounts.status.active'
              : 'citizenAccounts.status.locked',
          )}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'source',
      header: t('citizenAccounts.columns.source'),
      cell: ({ row }) => t(`citizenAccounts.source.${row.original.source}`),
    }),
    col.display({
      id: 'created',
      header: t('citizenAccounts.columns.created'),
      cell: ({ row }) => formatDateTime(row.original.created_at, lang),
    }),
    col.display({
      id: 'lastLogin',
      header: t('citizenAccounts.columns.lastLogin'),
      cell: ({ row }) =>
        row.original.last_login
          ? formatDateTime(row.original.last_login, lang)
          : t('citizenAccounts.never'),
    }),
  ])

  const exportCsv = () => {
    setExportError(null)
    downloadAccountsCsv(filters).catch((e: unknown) => setExportError(apiError(e)))
  }

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('citizenAccounts.title')}
        subtitle={t('citizenAccounts.subtitle')}
        actions={
          <Can perm="page.citizen_accounts">
            <Button variant="outline" onClick={exportCsv}>
              {t('citizenAccounts.export')}
            </Button>
          </Can>
        }
      />
      <form
        onSubmit={apply}
        className="grid items-end gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <TextField
          label={t('citizenAccounts.search')}
          hint={t('citizenAccounts.searchHint')}
          value={draft.q}
          onChange={(e) => setDraft({ ...draft, q: e.target.value })}
          className="lg:col-span-2"
        />
        <TextField
          label={t('citizenAccounts.nid')}
          hint={t('citizenAccounts.nidHint')}
          inputMode="numeric"
          autoComplete="off"
          value={draft.nid}
          onChange={(e) => setDraft({ ...draft, nid: e.target.value })}
        />
        <Field label={t('citizenAccounts.filter.status')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={draft.status}
              onChange={(e) =>
                setDraft({ ...draft, status: e.target.value as AccountFilters['status'] })
              }
            >
              <option value="">{t('citizenAccounts.filter.all')}</option>
              <option value="active">{t('citizenAccounts.status.active')}</option>
              <option value="locked">{t('citizenAccounts.status.locked')}</option>
              <option value="unverified">{t('citizenAccounts.status.unverified')}</option>
            </select>
          )}
        </Field>
        <Field label={t('citizenAccounts.filter.source')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={draft.source}
              onChange={(e) =>
                setDraft({ ...draft, source: e.target.value as AccountFilters['source'] })
              }
            >
              <option value="">{t('citizenAccounts.filter.all')}</option>
              <option value="SIGNUP">{t('citizenAccounts.source.SIGNUP')}</option>
              <option value="COUNTER">{t('citizenAccounts.source.COUNTER')}</option>
            </select>
          )}
        </Field>
        <TextField
          type="date"
          label={t('citizenAccounts.filter.from')}
          value={draft.created_from}
          onChange={(e) => setDraft({ ...draft, created_from: e.target.value })}
        />
        <TextField
          type="date"
          label={t('citizenAccounts.filter.to')}
          value={draft.created_to}
          onChange={(e) => setDraft({ ...draft, created_to: e.target.value })}
        />
        <Button type="submit">{t('citizenAccounts.apply')}</Button>
      </form>
      {exportError ? (
        <p role="alert" className="m-0 rounded-md border border-bad p-3 text-bad">
          {exportError}
        </p>
      ) : null}
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          caption={t('citizenAccounts.title')}
          columns={columns}
          data={q.data?.results ?? []}
          getRowId={(r) => r.id}
          isLoading={q.isLoading}
          onRowClick={(r) => void navigate(`/citizen-accounts/${r.id}`)}
          page={page}
          pageSize={PAGE_SIZE}
          total={q.data?.count ?? 0}
          onPageChange={setPage}
          emptyTitle={t('citizenAccounts.empty')}
        />
      )}
    </div>
  )
}

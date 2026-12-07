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
import {
  EMPTY_USER_FILTERS,
  PAGE_SIZE,
  useUsers,
  type UserFilters,
} from '@/features/iam/api/iamApi'
import { selectClass, TextField, Field } from '@/features/iam/components/fields'
import type { UserRow } from '@/features/iam/types'
import { ScopeLabel } from '@/features/iam/components/ScopePicker'

const col = createColumns<UserRow>()

export default function UsersPage() {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const [filters, setFilters] = useState<UserFilters>(EMPTY_USER_FILTERS)
  const [draft, setDraft] = useState<UserFilters>(EMPTY_USER_FILTERS)
  const [page, setPage] = useState(1)
  const q = useUsers(filters, page)

  const apply = (e: FormEvent) => {
    e.preventDefault()
    setFilters(draft)
    setPage(1)
  }

  const columns = col.columns([
    col.display({
      id: 'name',
      header: t('users.columns.name'),
      cell: ({ row }) => (
        <Link to={`/users/${row.original.id}`} className="font-semibold">
          {pickLang(row.original as unknown as Record<string, unknown>, 'full_name', lang) ||
            row.original.email}
        </Link>
      ),
    }),
    col.display({
      id: 'email',
      header: t('users.columns.email'),
      cell: ({ row }) => row.original.email,
    }),
    col.display({
      id: 'designation',
      header: t('users.columns.designation'),
      cell: ({ row }) =>
        pickLang(row.original as unknown as Record<string, unknown>, 'designation', lang),
    }),
    col.display({
      id: 'organisation',
      header: t('users.columns.organisation'),
      cell: ({ row }) =>
        pickLang(row.original.organisation as unknown as Record<string, unknown>, 'name', lang),
    }),
    col.display({
      id: 'office',
      header: t('users.columns.office'),
      cell: ({ row }) =>
        row.original.posting_office
          ? pickLang(
              row.original.posting_office as unknown as Record<string, unknown>,
              'name',
              lang,
            )
          : '—',
    }),
    col.display({
      id: 'roles',
      header: t('users.columns.roles'),
      cell: ({ row }) => (
        <span className="flex flex-wrap gap-1">
          {row.original.roles
            .filter((a) => a.status === 'ACTIVE')
            .map((a) => (
              <span key={a.id} className="inline-flex flex-wrap items-center gap-1">
                <StatusChip variant="neutral">
                  {pickLang(a.role as unknown as Record<string, unknown>, 'name', lang)}
                </StatusChip>
                <span className="text-[12.5px] text-muted">
                  <ScopeLabel scopeType={a.scope_type} scopeIds={a.scope_ids} />
                </span>
              </span>
            ))}
        </span>
      ),
    }),
    col.display({
      id: 'status',
      header: t('users.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.is_active ? 'good' : 'critical'}>
          {t(row.original.is_active ? 'status.active' : 'status.inactive')}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'lastLogin',
      header: t('users.columns.lastLogin'),
      cell: ({ row }) =>
        row.original.last_login ? formatDateTime(row.original.last_login, lang) : t('users.never'),
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('users.title')}
        subtitle={t('users.subtitle')}
        actions={
          <Can perm="user.manage">
            <Button asChild>
              <Link to="/users/new">{t('users.new')}</Link>
            </Button>
          </Can>
        }
      />
      <form
        onSubmit={apply}
        className="grid items-end gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-[2fr_1fr_auto]"
      >
        <TextField
          label={t('users.search')}
          value={draft.search}
          onChange={(e) => setDraft({ ...draft, search: e.target.value })}
        />
        <Field label={t('users.filter.status')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={draft.is_active}
              onChange={(e) =>
                setDraft({ ...draft, is_active: e.target.value as UserFilters['is_active'] })
              }
            >
              <option value="">{t('users.filter.all')}</option>
              <option value="true">{t('users.filter.active')}</option>
              <option value="false">{t('users.filter.inactive')}</option>
            </select>
          )}
        </Field>
        <Button type="submit">{t('loginEvents.filters.search')}</Button>
      </form>
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          caption={t('users.title')}
          columns={columns}
          data={q.data?.results ?? []}
          getRowId={(r) => r.id}
          isLoading={q.isLoading}
          onRowClick={(r) => void navigate(`/users/${r.id}`)}
          page={page}
          pageSize={PAGE_SIZE}
          total={q.data?.count ?? 0}
          onPageChange={setPage}
          emptyTitle={t('users.empty')}
        />
      )}
    </div>
  )
}

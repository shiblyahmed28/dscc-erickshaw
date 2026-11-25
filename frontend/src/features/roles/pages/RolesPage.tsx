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
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useRoles } from '@/features/iam/api/iamApi'
import type { Role } from '@/features/iam/types'

const col = createColumns<Role>()

export default function RolesPage() {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const q = useRoles()

  const columns = col.columns([
    col.display({
      id: 'name',
      header: t('roles.columns.name'),
      cell: ({ row }) => (
        <Link to={`/roles/${row.original.id}`} className="font-semibold">
          {pickLang(row.original as unknown as Record<string, unknown>, 'name', lang)}
        </Link>
      ),
    }),
    col.display({
      id: 'code',
      header: t('roles.columns.code'),
      cell: ({ row }) => <code className="text-[12.5px]">{row.original.code}</code>,
    }),
    col.display({
      id: 'kind',
      header: t('roles.columns.kind'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.is_system ? 'neutral' : 'good'}>
          {t(row.original.is_system ? 'roles.system' : 'roles.custom')}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'organisationKind',
      header: t('roles.columns.organisationKind'),
      cell: ({ row }) => t(`roleKind.${row.original.organisation_kind}`),
    }),
    col.display({
      id: 'rank',
      header: t('roles.columns.rank'),
      cell: ({ row }) => formatNumber(row.original.rank, lang),
    }),
    col.display({
      id: 'users',
      header: t('roles.columns.users'),
      cell: ({ row }) => formatNumber(row.original.user_count, lang),
    }),
    col.display({
      id: 'permissions',
      header: t('roles.columns.permissions'),
      cell: ({ row }) => formatNumber(row.original.permission_count, lang),
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('roles.title')}
        subtitle={t('roles.subtitle')}
        actions={
          <Can perm="role.manage">
            <Button asChild>
              <Link to="/roles/new">{t('roles.new')}</Link>
            </Button>
          </Can>
        }
      />
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          caption={t('roles.title')}
          columns={columns}
          data={q.data ?? []}
          getRowId={(r) => r.id}
          isLoading={q.isLoading}
          onRowClick={(r) => void navigate(`/roles/${r.id}`)}
          emptyTitle={t('roles.empty')}
        />
      )}
    </div>
  )
}

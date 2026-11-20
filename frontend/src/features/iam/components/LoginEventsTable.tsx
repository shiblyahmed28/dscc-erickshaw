import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useApiError } from '@/shared/api/useApiError'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { EMPTY_LOGIN_FILTERS, PAGE_SIZE, useLoginEvents, type LoginFilters } from '../api/iamApi'
import type { LoginEvent } from '../types'
import { Field, selectClass, TextField } from './fields'

const col = createColumns<LoginEvent>()
const RESULTS = ['SUCCESS', 'FAILURE', 'LOCKED', 'MFA_FAILED'] as const
const VARIANT = {
  SUCCESS: 'good',
  FAILURE: 'warning',
  LOCKED: 'critical',
  MFA_FAILED: 'warning',
} as const

/** Login history list with filters; ``userId`` narrows it to one user (the user-detail tab). */
export function LoginEventsTable({ userId }: { userId?: string }) {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const apiError = useApiError()
  const [filters, setFilters] = useState<LoginFilters>(EMPTY_LOGIN_FILTERS)
  const [draft, setDraft] = useState<LoginFilters>(EMPTY_LOGIN_FILTERS)
  const [page, setPage] = useState(1)
  const q = useLoginEvents(filters, page, userId)
  const set = (key: keyof LoginFilters) => (v: string) => setDraft({ ...draft, [key]: v })

  const apply = (e: FormEvent) => {
    e.preventDefault()
    setFilters(draft)
    setPage(1)
  }
  const clear = () => {
    setDraft(EMPTY_LOGIN_FILTERS)
    setFilters(EMPTY_LOGIN_FILTERS)
    setPage(1)
  }

  const columns = col.columns([
    col.display({
      id: 'at',
      header: t('loginEvents.columns.at'),
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{formatDateTime(row.original.at, lang)}</span>
      ),
    }),
    ...(userId
      ? []
      : [
          col.display({
            id: 'user',
            header: t('loginEvents.columns.user'),
            cell: ({ row }) =>
              row.original.user?.email ?? (
                <em className="text-muted">{t('loginEvents.unknown')}</em>
              ),
          }),
        ]),
    col.display({
      id: 'result',
      header: t('loginEvents.columns.result'),
      cell: ({ row }) => (
        <StatusChip variant={VARIANT[row.original.result]}>
          {t(`loginEvents.result.${row.original.result}`)}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'ip',
      header: t('loginEvents.columns.ip'),
      cell: ({ row }) => row.original.ip ?? '—',
    }),
  ])

  return (
    <div className="grid gap-4">
      <form
        onSubmit={apply}
        className="grid items-end gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-4"
      >
        {userId ? null : (
          <TextField
            label={t('loginEvents.filters.email')}
            value={draft.email}
            onChange={(e) => set('email')(e.target.value)}
          />
        )}
        <Field label={t('loginEvents.filters.result')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={draft.result}
              onChange={(e) => set('result')(e.target.value)}
            >
              <option value="">{t('loginEvents.filters.all')}</option>
              {RESULTS.map((r) => (
                <option key={r} value={r}>
                  {t(`loginEvents.result.${r}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('loginEvents.filters.from')}
          type="date"
          value={draft.date_from}
          onChange={(e) => set('date_from')(e.target.value)}
        />
        <TextField
          label={t('loginEvents.filters.to')}
          type="date"
          value={draft.date_to}
          onChange={(e) => set('date_to')(e.target.value)}
        />
        <div className="flex gap-2 sm:col-span-4">
          <Button type="submit">{t('loginEvents.filters.search')}</Button>
          <Button type="button" variant="ghost" onClick={clear}>
            {t('loginEvents.filters.clear')}
          </Button>
        </div>
      </form>
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          caption={t('loginEvents.title')}
          columns={columns}
          data={q.data?.results ?? []}
          getRowId={(r) => String(r.id)}
          isLoading={q.isLoading}
          page={page}
          pageSize={PAGE_SIZE}
          total={q.data?.count ?? 0}
          onPageChange={setPage}
          emptyTitle={t('loginEvents.empty')}
        />
      )}
    </div>
  )
}

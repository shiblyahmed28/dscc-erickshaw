import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { FilterSentence } from '@/features/nothi/FilterSentence'
import { useUiStyle } from '@/shared/style/context'
import { FacetShell, type FacetGroup } from '@/features/poth/FacetShell'
import { columnChoices, useHiddenColumns } from '@/features/poth/useHiddenColumns'
import { useFacetCounts } from '@/features/poth/useFacetCounts'
import { EMPTY_FILTERS, PAGE_SIZE, usePersonList, type PersonFilters } from '../api/personApi'
import type { DriverRow, NidVerifyStatus, PersonRow } from '../types'

const STATUS_VARIANT: Record<NidVerifyStatus, ChipVariant> = {
  UNVERIFIED: 'neutral',
  MANUAL_VERIFIED: 'good',
  API_VERIFIED: 'good',
  FAILED: 'critical',
}

const col = createColumns<DriverRow>()

/** Owners and Drivers lists share this page; the NID and mobile are shown in full (ADR-X01). */
export function PersonListPage({ kind }: { kind: 'owners' | 'drivers' }) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const { style } = useUiStyle()
  const [filters, setFilters] = useState<PersonFilters>(EMPTY_FILTERS)
  const [draft, setDraft] = useState<PersonFilters>(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const q = usePersonList<DriverRow>(kind, filters, page)
  const poth = style === 'poth'
  const [hidden, setHidden] = useHiddenColumns(kind)
  const STATUSES = ['UNVERIFIED', 'MANUAL_VERIFIED', 'API_VERIFIED', 'FAILED'] as const
  const counts = useFacetCounts(
    `/person/${kind}/`,
    { q: filters.q, verify_status: filters.verify_status, over_limit: filters.over_limit ?? '' },
    [
      { key: 'verify_status', values: [...STATUSES] },
      ...(kind === 'owners' ? [{ key: 'over_limit', values: ['true'] }] : []),
    ],
    poth,
  )
  const facet = (patch: Partial<PersonFilters>) => {
    setFilters((f) => ({ ...f, ...patch }))
    setDraft((d) => ({ ...d, ...patch }))
    setPage(1)
  }
  const groups: FacetGroup[] = [
    {
      key: 'verify_status',
      label: t('list.sentence.status'),
      value: filters.verify_status,
      onChange: (value) => facet({ verify_status: value as PersonFilters['verify_status'] }),
      options: STATUSES.map((s) => ({
        value: s,
        label: t(`status.${s}`),
        count: counts[`verify_status:${s}`],
      })),
    },
    ...(kind === 'owners'
      ? [
          {
            key: 'over_limit',
            label: t('list.overLimit'),
            value: filters.over_limit ?? '',
            onChange: (value: string) =>
              facet({ over_limit: value as PersonFilters['over_limit'] }),
            options: [
              { value: 'true', label: t('list.overLimit'), count: counts['over_limit:true'] },
            ],
          },
        ]
      : []),
  ]
  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)

  const apply = (e: FormEvent) => {
    e.preventDefault()
    setFilters(draft)
    setPage(1)
  }

  const columns = col.columns([
    col.display({
      id: 'name',
      header: t('list.columns.name'),
      cell: ({ row }) => (
        <span className="flex flex-wrap items-center gap-2">
          <Link to={`/${kind}/${row.original.id}`} className="font-semibold">
            {pickLang(row.original as unknown as Record<string, unknown>, 'name', lang)}
          </Link>
          {kind === 'drivers' && row.original.has_licence_application === false ? (
            <StatusChip variant="warning">{t('list.noLicenceApplication')}</StatusChip>
          ) : null}
        </span>
      ),
    }),
    col.display({
      id: 'number',
      header: t('list.columns.number'),
      cell: ({ row }) =>
        digits((kind === 'owners' ? row.original.owner_no : row.original.driver_no) ?? '—'),
    }),
    col.display({
      id: 'nid',
      header: t('list.columns.nid'),
      cell: ({ row }) => (
        <span dir="ltr" className="font-mono">
          {digits(row.original.nid) || '—'}
        </span>
      ),
    }),
    col.display({
      id: 'mobile',
      header: t('list.columns.mobile'),
      cell: ({ row }) => (
        <span dir="ltr" className="font-mono">
          {digits(row.original.mobile) || '—'}
        </span>
      ),
    }),
    col.display({
      id: 'ward',
      header: t('list.columns.ward'),
      cell: ({ row }) =>
        row.original.present_ward_number
          ? t('list.ward', { n: formatNumber(row.original.present_ward_number, lang) })
          : '—',
    }),
    ...(kind === 'drivers'
      ? [
          col.display({
            id: 'training',
            header: t('list.columns.training'),
            cell: ({ row }) => t(`training.${row.original.training_status || 'NONE'}`),
          }),
          col.display({
            id: 'card',
            header: t('list.columns.card'),
            cell: ({ row }) => t(`card.${row.original.card_status || 'NOT_ISSUED'}`),
          }),
        ]
      : []),
    col.display({
      id: 'status',
      header: t('list.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={STATUS_VARIANT[row.original.nid_verify_status]}>
          {t(`status.${row.original.nid_verify_status}`)}
        </StatusChip>
      ),
    }),
  ])

  const table = q.isError ? (
    <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  ) : (
    <DataTable
      hiddenColumns={poth ? hidden : undefined}
      caption={t(`${kind}.title`)}
      columns={columns}
      data={(q.data?.results ?? []) as DriverRow[]}
      getRowId={(r: PersonRow) => r.id}
      isLoading={q.isLoading}
      onRowClick={(r: PersonRow) => void navigate(`/${kind}/${r.id}`)}
      page={page}
      pageSize={PAGE_SIZE}
      total={q.data?.count ?? 0}
      onPageChange={setPage}
    />
  )

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t(`${kind}.title`)}
        subtitle={t(`${kind}.subtitle`)}
        // a driver profile comes only from a driving licence application, so adding a person
        // here would add nobody to this list
        actions={
          kind === 'owners' ? (
            <Can perm="person.create">
              <Button asChild>
                <Link to="/persons/new">{t('list.add')}</Link>
              </Button>
            </Can>
          ) : null
        }
      />
      {poth ? (
        <form
          onSubmit={apply}
          className="flex flex-wrap items-center gap-2"
          data-slot="register-search"
        >
          <input
            type="search"
            aria-label={t('list.search')}
            placeholder={t('list.search')}
            value={draft.q}
            autoComplete="off"
            onChange={(e) => setDraft({ ...draft, q: e.target.value })}
            className="min-h-11 min-w-0 flex-1 rounded-[var(--radius)] border border-line-strong bg-surface px-3"
          />
          <Button type="submit">{t('list.searchButton')}</Button>
        </form>
      ) : style === 'nothi' ? (
        <FilterSentence
          lead={t('list.sentence.lead')}
          applyLabel={t('list.searchButton')}
          onApply={apply}
          fields={[
            {
              kind: 'select',
              key: 'status',
              label: t('list.sentence.status'),
              value: draft.verify_status,
              onChange: (v) =>
                setDraft({ ...draft, verify_status: v as PersonFilters['verify_status'] }),
              any: t('list.allStatuses'),
              options: (['UNVERIFIED', 'MANUAL_VERIFIED', 'API_VERIFIED', 'FAILED'] as const).map(
                (s) => ({ value: s, label: t(`status.${s}`) }),
              ),
            },
            ...(kind === 'owners'
              ? [
                  {
                    kind: 'check' as const,
                    key: 'over',
                    label: t('list.overLimit'),
                    value: draft.over_limit === 'true',
                    onChange: (on: boolean) => setDraft({ ...draft, over_limit: on ? 'true' : '' }),
                  },
                ]
              : []),
            {
              kind: 'text',
              key: 'q',
              label: t('list.sentence.q'),
              value: draft.q,
              onChange: (v) => setDraft({ ...draft, q: v }),
            },
          ]}
        />
      ) : (
        <form
          onSubmit={apply}
          className="grid items-end gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-[2fr_1fr_auto_auto]"
        >
          <TextField
            label={t('list.search')}
            value={draft.q}
            autoComplete="off"
            onChange={(e) => setDraft({ ...draft, q: e.target.value })}
          />
          <Field label={t('list.status')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={draft.verify_status}
                onChange={(e) =>
                  setDraft({
                    ...draft,
                    verify_status: e.target.value as PersonFilters['verify_status'],
                  })
                }
              >
                <option value="">{t('list.allStatuses')}</option>
                {(['UNVERIFIED', 'MANUAL_VERIFIED', 'API_VERIFIED', 'FAILED'] as const).map((s) => (
                  <option key={s} value={s}>
                    {t(`status.${s}`)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          {kind === 'owners' ? (
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={draft.over_limit === 'true'}
                onChange={(e) => setDraft({ ...draft, over_limit: e.target.checked ? 'true' : '' })}
              />
              {t('list.overLimit')}
            </label>
          ) : null}
          <Button type="submit">{t('list.searchButton')}</Button>
        </form>
      )}
      {poth ? (
        <FacetShell
          groups={groups}
          columns={columnChoices(columns)}
          hidden={hidden}
          onHidden={setHidden}
        >
          {table}
        </FacetShell>
      ) : (
        table
      )}
    </div>
  )
}

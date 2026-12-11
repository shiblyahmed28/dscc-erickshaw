import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useWards } from '@/features/geo/api/geoApi'
import { FilterSentence } from '@/features/nothi/FilterSentence'
import { useUiStyle } from '@/shared/style/context'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  LICENCE_KINDS,
  LICENCE_STATUSES,
  type LicenceFilters,
  useLicences,
} from '../api/licenceApi'
import { LICENCE_STATUS_VARIANT } from '../status'

const EXPIRING = ['7', '30', '60', '90']
const PAGE_SIZE = 25 // the API's default page size (core/pagination.py)
const EMPTY: LicenceFilters = { kind: '', status: '', ward: '', expiring: '', q: '', page: 1 }

/** Every licence of every module (X3.1): filters kind, status, ward and "ending within". */
export default function LicencesPage() {
  const { t } = useTranslation('licences')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const { style } = useUiStyle()
  const [filters, setFilters] = useState<LicenceFilters>(EMPTY)
  const [text, setText] = useState('')
  const wards = useWards()
  const q = useLicences(filters)
  const set = (key: keyof LicenceFilters, value: string) =>
    setFilters((f) => ({ ...f, [key]: value, page: 1 }))
  const pick = (bn: string, en: string) => (lang === 'bn' ? bn : en || bn)

  return (
    <div className="grid gap-4">
      <PageHeader title={t('title')} />
      {style === 'nothi' ? (
        <FilterSentence
          lead={t('filters.sentence.lead')}
          applyLabel={t('filters.apply')}
          onApply={(e) => {
            e.preventDefault()
            set('q', text.trim())
          }}
          fields={[
            {
              kind: 'select',
              key: 'kind',
              label: t('filters.sentence.kind'),
              value: filters.kind,
              onChange: (v) => set('kind', v),
              any: t('filters.any'),
              options: LICENCE_KINDS.map((k) => ({ value: k, label: t(`kinds.${k}`) })),
            },
            {
              kind: 'select',
              key: 'status',
              label: t('filters.sentence.status'),
              value: filters.status,
              onChange: (v) => set('status', v),
              any: t('filters.any'),
              options: LICENCE_STATUSES.map((s) => ({ value: s, label: t(`statuses.${s}`) })),
            },
            {
              kind: 'select',
              key: 'ward',
              label: t('filters.sentence.ward'),
              value: filters.ward,
              onChange: (v) => set('ward', v),
              any: t('filters.any'),
              options: (wards.data ?? []).map((w) => ({
                value: w.id,
                label: pick(w.name_bn, w.name_en),
              })),
            },
            {
              kind: 'select',
              key: 'expiring',
              label: t('filters.sentence.expiring'),
              value: filters.expiring,
              onChange: (v) => set('expiring', v),
              any: t('filters.any'),
              options: EXPIRING.map((d) => ({
                value: d,
                label: t('filters.days', { n: formatNumber(Number(d), lang) }),
              })),
            },
            {
              kind: 'text',
              key: 'q',
              label: t('filters.sentence.q'),
              value: text,
              onChange: setText,
            },
          ]}
        />
      ) : (
        <form
          className="grid gap-3 rounded-xl border border-line bg-surface p-3 sm:grid-cols-2 lg:grid-cols-5"
          onSubmit={(e) => {
            e.preventDefault()
            set('q', text.trim())
          }}
        >
          <Field label={t('filters.kind')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={filters.kind}
                onChange={(e) => set('kind', e.target.value)}
              >
                <option value="">{t('filters.any')}</option>
                {LICENCE_KINDS.map((k) => (
                  <option key={k} value={k}>
                    {t(`kinds.${k}`)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label={t('filters.status')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={filters.status}
                onChange={(e) => set('status', e.target.value)}
              >
                <option value="">{t('filters.any')}</option>
                {LICENCE_STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {t(`statuses.${s}`)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label={t('filters.ward')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={filters.ward}
                onChange={(e) => set('ward', e.target.value)}
              >
                <option value="">{t('filters.any')}</option>
                {(wards.data ?? []).map((w) => (
                  <option key={w.id} value={w.id}>
                    {pick(w.name_bn, w.name_en)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label={t('filters.expiring')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={filters.expiring}
                onChange={(e) => set('expiring', e.target.value)}
              >
                <option value="">{t('filters.any')}</option>
                {EXPIRING.map((d) => (
                  <option key={d} value={d}>
                    {t('filters.days', { n: formatNumber(Number(d), lang) })}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label={t('filters.q')}>
            {(id) => (
              <div className="flex gap-2">
                <Input
                  id={id}
                  className="min-h-11"
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                />
                <Button type="submit" variant="outline" className="min-h-11">
                  {t('filters.apply')}
                </Button>
              </div>
            )}
          </Field>
        </form>
      )}

      {q.isLoading ? (
        <LoadingState />
      ) : q.isError || !q.data ? (
        <ErrorState
          message={q.isError ? apiError(q.error) : t('loadFailed')}
          onRetry={() => void q.refetch()}
        />
      ) : q.data.results.length === 0 ? (
        <EmptyState title={t('noneFound')} />
      ) : (
        <>
          <div className="overflow-x-auto rounded-xl border border-line">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="bg-surface text-start">
                  {(
                    ['number', 'kind', 'holder', 'subject', 'ward', 'status', 'validUntil'] as const
                  ).map((c) => (
                    <th key={c} scope="col" className="p-2 text-start">
                      {t(`col.${c}`)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {q.data.results.map((l) => (
                  <tr key={l.id} className="border-t border-line hover:bg-soft">
                    <td className="p-2 font-mono">
                      <Link
                        to={`/licences/${l.id}`}
                        className="inline-block min-h-11 content-center underline"
                      >
                        {l.licence_no}
                      </Link>
                    </td>
                    <td className="p-2">{t(`kinds.${l.kind}`)}</td>
                    <td className="p-2">{pick(l.holder.bn, l.holder.en)}</td>
                    <td className="p-2">{pick(l.subject.bn, l.subject.en) || '—'}</td>
                    <td className="p-2">
                      {l.ward_name ? pick(l.ward_name.bn, l.ward_name.en) : '—'}
                    </td>
                    <td className="p-2">
                      <StatusChip variant={LICENCE_STATUS_VARIANT[l.status]}>
                        {t(`statuses.${l.status}`)}
                      </StatusChip>
                    </td>
                    <td className="p-2">
                      {l.valid_until ? formatDate(l.valid_until, lang) : t('field.followsCompany')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="m-0 text-sm text-muted">
              {t('count', { n: formatNumber(q.data.count, lang) })}
            </p>
            <div className="flex gap-2">
              <Button
                variant="outline"
                className="min-h-11"
                disabled={filters.page <= 1}
                onClick={() => setFilters((f) => ({ ...f, page: f.page - 1 }))}
              >
                {tc('table.previous')}
              </Button>
              <Button
                variant="outline"
                className="min-h-11"
                disabled={filters.page * PAGE_SIZE >= q.data.count}
                onClick={() => setFilters((f) => ({ ...f, page: f.page + 1 }))}
              >
                {tc('table.next')}
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { RecordLink } from '@/shared/auth/RecordLink'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useRegistrations, type RegistrationFilters } from '../api/registrationApi'
import { StatusWordChip } from '../components/StatusWordChip'

const EMPTY: RegistrationFilters = { search: '', status: '', eligible: '' }

/** `/registrations`: issued registrations with plate search, status and eligibility filters. */
export default function RegistrationsPage() {
  const { t } = useTranslation('registration')
  const lang = useLang()
  const apiError = useApiError()
  const [draft, setDraft] = useState<RegistrationFilters>(EMPTY)
  const [filters, setFilters] = useState<RegistrationFilters>(EMPTY)
  const [page, setPage] = useState(1)
  const q = useRegistrations(filters, page)
  const rows = q.data?.results ?? []
  return (
    <div className="grid gap-4">
      <PageHeader title={t('list.title')} subtitle={t('list.subtitle')} />
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          setFilters(draft)
          setPage(1)
        }}
      >
        <label className="grid gap-1 text-sm">
          {t('list.search')}
          <Input
            value={draft.search ?? ''}
            onChange={(e) => setDraft({ ...draft, search: e.target.value })}
            className="h-11"
            placeholder="গ-০০০১ / GA-0001"
          />
        </label>
        <label className="grid gap-1 text-sm">
          {t('list.status')}
          <select
            className="min-h-11 rounded-md border border-line bg-surface px-2"
            value={draft.status ?? ''}
            onChange={(e) => setDraft({ ...draft, status: e.target.value })}
          >
            <option value="">{t('list.any')}</option>
            {['ACTIVE', 'SUSPENDED', 'CANCELLED', 'EXPIRED'].map((s) => (
              <option key={s} value={s}>
                {t(`regStatus.${s}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm">
          {t('list.eligible')}
          <select
            className="min-h-11 rounded-md border border-line bg-surface px-2"
            value={draft.eligible ?? ''}
            onChange={(e) =>
              setDraft({ ...draft, eligible: e.target.value as RegistrationFilters['eligible'] })
            }
          >
            <option value="">{t('list.any')}</option>
            <option value="true">{t('list.yes')}</option>
            <option value="false">{t('list.no')}</option>
          </select>
        </label>
        <Button type="submit" className="min-h-11">
          {t('list.apply')}
        </Button>
      </form>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={t('list.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('list.title')}>
          {rows.map((r) => (
            <li
              key={r.id}
              className="relative hover:bg-soft flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3"
            >
              <span
                className="rounded px-2 py-0.5 text-sm font-semibold text-white"
                style={{ backgroundColor: r.zone.colour_hex }}
              >
                {lang === 'bn' ? r.plate_no_bn : r.plate_no_en}
              </span>
              {/* the link covers the whole card */}
              <RecordLink
                to={`/vehicles/${r.vehicle_id}`}
                className="font-semibold after:absolute after:inset-0 after:rounded-xl"
                dir="ltr"
              >
                {r.registration_no}
              </RecordLink>
              <StatusWordChip status={r.status_word} />
              <span className="text-sm text-muted" dir="ltr">
                {r.chassis_no}
              </span>
              <span className="ms-auto text-xs text-muted">
                {t('validUntil')}: {formatDate(r.valid_until, lang)}
              </span>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <Button variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>
          ‹
        </Button>
        <Button
          variant="outline"
          disabled={(q.data?.count ?? 0) <= page * 25}
          onClick={() => setPage(page + 1)}
        >
          ›
        </Button>
      </div>
    </div>
  )
}

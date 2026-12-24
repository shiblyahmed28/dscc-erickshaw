import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useAccess } from '@/shared/auth/useAccess'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Pager } from '@/shared/components/Pager'
import { usePageGuard } from '@/shared/hooks/usePageGuard'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCertificates, useInspections } from '../api/fitnessApi'
import { CertificateActions } from '../components/CertificateActions'
import { CertificateChip, ResultChip } from '../components/CertificateChip'

type Tab = 'inspections' | 'certificates' | 'countersign'

function Inspections() {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  const apiError = useApiError()
  const [open, setOpen] = useState(false)
  const [page, setPage] = useState(1)
  const q = useInspections({ open }, page)
  const rows = q.data?.results ?? []
  return (
    <div className="grid gap-3">
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={open}
          onChange={(e) => {
            setOpen(e.target.checked)
            setPage(1)
          }}
        />
        {t('list.onlyOpen')}
      </label>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={t('list.noInspections')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('tab.inspections')}>
          {rows.map((r) => (
            <li
              key={r.id}
              className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface p-3"
            >
              <Link to={`/fitness/inspections/${r.id}`} className="min-h-6 font-semibold">
                {r.inspection_no}
              </Link>
              <span dir="ltr" className="text-sm">
                {r.chassis_no}
              </span>
              <span className="text-sm text-muted">{t(`kind.${r.kind}`)}</span>
              <ResultChip result={r.result} />
              <span className="ms-auto text-xs text-muted">
                {formatDateTime(r.inspected_at, lang)}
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

function Certificates({ status }: { status: string }) {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const q = useCertificates({ status }, page)
  usePageGuard(q.error, page, setPage)
  const rows = q.data?.results ?? []
  if (q.isLoading) return <LoadingState />
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  if (rows.length === 0)
    return <EmptyState title={status ? t('list.noQueue') : t('list.noCertificates')} />
  return (
    <div className="grid gap-3">
      <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('tab.certificates')}>
        {rows.map((c) => (
          <li key={c.id} className="grid gap-2 rounded-xl border border-line bg-surface p-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">{c.cert_no}</span>
              <CertificateChip status={c.status} />
              <span dir="ltr" className="text-sm">
                {c.chassis_no}
              </span>
              <Link to={`/fitness/inspections/${c.inspection_id}`} className="text-sm">
                {c.inspection_no}
              </Link>
              <span className="ms-auto text-xs text-muted">
                {c.valid_until ? t('cert.until', { date: formatDate(c.valid_until, lang) }) : ''}
              </span>
            </div>
            <CertificateActions cert={c} />
          </li>
        ))}
      </ul>
      <Pager total={q.data?.count ?? 0} page={page} onPageChange={setPage} />
    </div>
  )
}

/** `/fitness`: inspections, certificates and (for the Traffic Division) the countersign queue. */
export default function FitnessPage() {
  const { t } = useTranslation('fitness')
  const access = useAccess()
  const tabs: Tab[] = access.has('fitness.countersign')
    ? ['countersign', 'inspections', 'certificates']
    : ['inspections', 'certificates']
  const [tab, setTab] = useState<Tab>(tabs[0] as Tab)
  return (
    <div className="grid gap-4">
      <PageHeader title={t('title')} subtitle={t('subtitle')} />
      <div role="tablist" aria-label={t('title')} className="flex flex-wrap gap-2">
        {tabs.map((k) => (
          <button
            key={k}
            role="tab"
            aria-selected={tab === k}
            onClick={() => setTab(k)}
            className={`min-h-11 rounded-full border px-4 text-sm ${tab === k ? 'border-brand bg-brand text-white' : 'border-line bg-surface'}`}
          >
            {t(`tab.${k}`)}
          </button>
        ))}
      </div>
      {tab === 'inspections' ? <Inspections /> : null}
      {tab === 'certificates' ? <Certificates key="all" status="" /> : null}
      {tab === 'countersign' ? <Certificates key="queue" status="PENDING_COUNTERSIGN" /> : null}
    </div>
  )
}

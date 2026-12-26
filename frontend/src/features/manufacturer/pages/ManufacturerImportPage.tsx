import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { rowProblemText } from '@/shared/i18n/rowProblems'
import { useLang } from '@/shared/i18n/useLang'
import {
  downloadTemplate,
  type ImportReport,
  type PortalBatch,
  useImportList,
  usePortalBatches,
  useSubmit,
} from '../api/portalApi'
import { LicenceBanner } from '../components/LicenceBanner'

function Report({ r }: { r: ImportReport }) {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const n = (v: number) => formatNumber(v, lang)
  return (
    <section
      aria-label={t('import.report')}
      className="grid gap-2 rounded-2xl border border-line bg-surface p-4"
      data-testid="report"
    >
      <p className="m-0">
        {t('import.summary', { rows: n(r.rows), create: n(r.create), images: n(r.images) })}
      </p>
      {r.errors.length > 0 ? (
        <ul className="m-0 grid list-none gap-1 p-0 text-sm text-bad">
          {r.errors.map((e) => (
            <li key={e.row}>
              {t('import.row', { row: n(e.row) })}: {rowProblemText(e, lang)}
            </li>
          ))}
        </ul>
      ) : (
        <p className="m-0 text-sm text-good">{t('import.ok')}</p>
      )}
      {r.unmatched_images.length > 0 ? (
        <p className="m-0 text-sm text-warn">
          {t('import.unmatched')}: {r.unmatched_images.join(', ')}
        </p>
      ) : null}
    </section>
  )
}

function BatchRow({ b }: { b: PortalBatch }) {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const apiError = useApiError()
  const submit = useSubmit()
  const drafts = (b.counts.DRAFT ?? 0) + (b.counts.RETURNED ?? 0)
  return (
    <li className="grid gap-2 rounded-2xl border border-line bg-surface p-4" data-testid="batch">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong className="font-mono">{b.batch_no}</strong>
        <span className="rounded-full bg-soft px-3 py-1 text-sm">{t(`batch.${b.status}`)}</span>
      </div>
      <p className="m-0 text-sm">
        {b.source_file_name || t('batch.manual')} · {formatDate(b.created_at, lang)}
      </p>
      <p className="m-0 text-sm text-muted">
        {Object.entries(b.counts)
          .map(([k, n]) => `${t(`status.${k}`)}: ${formatNumber(n, lang)}`)
          .join(' · ')}
      </p>
      {drafts > 0 ? (
        <Can perm="manufacturer.chassis_manage">
          <div>
            <Button
              size="sm"
              className="min-h-11"
              disabled={submit.isPending}
              onClick={() =>
                void submit
                  .mutateAsync({ batch: b.id })
                  .then((r) =>
                    toast.success(t('batch.submitted', { n: formatNumber(r.submitted, lang) })),
                  )
                  .catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('batch.submit', { n: formatNumber(drafts, lang) })}
            </Button>
          </div>
        </Can>
      ) : null}
    </li>
  )
}

/** Import a list (Excel/CSV) with its pictures (one ZIP): check first, then import as drafts. */
export default function ManufacturerImportPage() {
  const { t } = useTranslation('manufacturer')
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const lang = useLang()
  const batches = usePortalBatches(page)
  const importer = useImportList()
  const [file, setFile] = useState<File | null>(null)
  const [images, setImages] = useState<File | null>(null)
  const [report, setReport] = useState<ImportReport | null>(null)
  const [round, setRound] = useState(0)
  const clean = report !== null && report.errors.length === 0 && report.create > 0

  const run = (dryRun: boolean) => {
    if (!file) return
    void importer
      .mutateAsync({ file, images, dryRun })
      .then((r) => {
        setReport(dryRun ? r : null)
        if (!dryRun) {
          toast.success(t('import.done', { n: formatNumber(r.create, lang) }))
          setFile(null)
          setImages(null)
          setRound((n) => n + 1) // empties the two file fields
        }
      })
      .catch((e: unknown) => toast.error(apiError(e)))
  }

  return (
    <div className="grid gap-4">
      <PageHeader title={t('import.title')} subtitle={t('import.subtitle')} />
      <LicenceBanner />
      <Can perm="manufacturer.chassis_manage">
        <section className="grid gap-3 rounded-2xl border border-line bg-surface p-4">
          <div>
            <Button
              variant="outline"
              className="min-h-11"
              onClick={() =>
                void downloadTemplate().catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('import.template')}
            </Button>
          </div>
          <label className="grid gap-1 text-sm">
            {t('import.file')}
            <input
              key={`list-${round}`}
              type="file"
              accept=".xlsx,.csv"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null)
                setReport(null)
              }}
            />
          </label>
          <label className="grid gap-1 text-sm">
            {t('import.images')}
            <input
              key={`images-${round}`}
              type="file"
              accept=".zip"
              onChange={(e) => {
                setImages(e.target.files?.[0] ?? null)
                setReport(null)
              }}
            />
          </label>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              className="min-h-11"
              disabled={!file || importer.isPending}
              onClick={() => run(true)}
            >
              {t('import.check')}
            </Button>
            <Button
              className="min-h-11"
              disabled={!clean || importer.isPending}
              onClick={() => run(false)}
            >
              {t('import.apply')}
            </Button>
          </div>
        </section>
      </Can>
      {report ? <Report r={report} /> : null}
      <h2 className="m-0 text-lg">{t('batch.title')}</h2>
      {batches.isPending ? (
        <LoadingState />
      ) : batches.isError ? (
        <ErrorState onRetry={() => void batches.refetch()} />
      ) : batches.data.results.length === 0 ? (
        <EmptyState title={t('batch.empty')} />
      ) : (
        <>
          <ul className="m-0 grid list-none gap-3 p-0">
            {batches.data.results.map((b) => (
              <BatchRow key={b.id} b={b} />
            ))}
          </ul>
          <Pager total={batches.data.count} page={page} onPageChange={setPage} />
        </>
      )}
    </div>
  )
}

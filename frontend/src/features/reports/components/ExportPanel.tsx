import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { createReportExport, getReportDownloadUrl, getReportExport } from '../api/reportsApi'
import type { ReportExport } from '../types'

type Props = {
  /** The saved report to export; empty when only an existing export is shown. */
  definitionId: string
  canExport: boolean
  /** Show this export (the link in the "export ready" notification). */
  initialExportId?: string
}

/** Make an export, follow it until it is ready and fetch its download link; a failed or expired
 * one can be made again. */
export function ExportPanel({ definitionId, canExport, initialExportId = '' }: Props) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const [format, setFormat] = useState<ReportExport['format']>('XLSX')
  const [exportId, setExportId] = useState(initialExportId)
  const [downloadUrl, setDownloadUrl] = useState('')
  const exportStatus = useQuery({
    queryKey: ['reports', 'exports', exportId],
    queryFn: () => getReportExport(exportId),
    enabled: Boolean(exportId),
    refetchInterval: (query) => (query.state.data?.status === 'PENDING' ? 2000 : false),
  })
  const status = exportStatus.data
  const source = definitionId || status?.definition_id || ''
  const create = useMutation({
    mutationFn: () =>
      createReportExport(source, definitionId ? format : (status?.format ?? format)),
    onSuccess: (reportExport) => {
      setExportId(reportExport.id)
      setDownloadUrl('')
    },
    onError: (error: unknown) => toast.error(apiError(error)),
  })
  const download = useMutation({
    mutationFn: () => getReportDownloadUrl(exportId),
    onSuccess: ({ download_url }) => setDownloadUrl(download_url),
    onError: (error: unknown) => {
      toast.error(apiError(error))
      void exportStatus.refetch() // it may have expired meanwhile
    },
  })

  if (!canExport) return null
  const over = status?.status === 'FAILED' || status?.status === 'EXPIRED'
  const failure = lang === 'bn' ? status?.error_bn : status?.error_en
  return (
    <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
      <h2 className="font-semibold">{t('reports.export')}</h2>
      <div className="flex flex-wrap items-end gap-3">
        {definitionId ? (
          <>
            <label className="grid gap-1 text-sm">
              {t('reports.format')}
              <select
                className="min-h-11 rounded-md border border-line bg-canvas px-3"
                value={format}
                onChange={(event) => setFormat(event.target.value as ReportExport['format'])}
              >
                <option value="XLSX">{t('reports.xlsx')}</option>
                <option value="CSV">{t('reports.csv')}</option>
                <option value="PDF">{t('reports.pdf')}</option>
              </select>
            </label>
            <Button
              className="min-h-11"
              disabled={create.isPending || status?.status === 'PENDING'}
              onClick={() => create.mutate()}
            >
              {t('reports.createExport')}
            </Button>
          </>
        ) : null}
        {status ? (
          <span role="status" className="text-sm">
            {t(`reports.exportStatus.${status.status}`)}
            {status.status === 'READY' && status.expires_at
              ? ` · ${t('reports.availableUntil', { when: formatDateTime(status.expires_at, lang) })}`
              : ''}
          </span>
        ) : null}
        {exportStatus.isError ? (
          <span role="alert" className="text-sm text-bad">
            {apiError(exportStatus.error)}
          </span>
        ) : null}
        {status?.status === 'READY' && !downloadUrl ? (
          <Button
            variant="outline"
            className="min-h-11"
            disabled={download.isPending}
            onClick={() => download.mutate()}
          >
            {t('reports.prepareDownload')}
          </Button>
        ) : null}
        {downloadUrl && !over ? (
          <a
            className="inline-flex min-h-11 items-center rounded-md border border-line px-4 text-sm font-medium underline"
            href={downloadUrl}
            target="_blank"
            rel="noreferrer"
          >
            {t('reports.download')}
          </a>
        ) : null}
        {over && source ? (
          <Button
            variant="outline"
            className="min-h-11"
            disabled={create.isPending}
            onClick={() => create.mutate()}
          >
            {t('reports.exportAgain')}
          </Button>
        ) : null}
        {status?.status === 'FAILED' && failure ? (
          <span role="alert" className="text-sm text-bad">
            {failure}
          </span>
        ) : null}
      </div>
    </section>
  )
}

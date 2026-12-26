import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { formatNumber } from '@/shared/i18n/format'
import { rowProblemText } from '@/shared/i18n/rowProblems'
import { useLang } from '@/shared/i18n/useLang'
import {
  downloadAreaTemplate,
  useAreaBatches,
  useImportAreas,
  useRollbackBatch,
  type ImportReport,
} from '../api/areaApi'

/** Excel/CSV import: template, dry run, apply, and rolling back an earlier batch. */
export function AreaImportDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation('geo')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const imp = useImportAreas()
  const batches = useAreaBatches()
  const rollback = useRollbackBatch()
  const [file, setFile] = useState<File | null>(null)
  const [report, setReport] = useState<ImportReport | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const n = (v: number) => formatNumber(v, lang)

  const run = (dry: boolean) => {
    if (!file) return
    setMessage(null)
    imp.mutate(
      { file, dry_run: dry },
      {
        onSuccess: (r) => {
          setReport(r)
          if (!dry) toast.success(t('areas.imported', { count: n(r.create + r.update) }))
        },
        onError: (e) => setMessage(apiError(e)),
      },
    )
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t('areas.importTitle')}</DialogTitle>
          <DialogDescription>{t('areas.importHint')}</DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="ghost" onClick={() => void downloadAreaTemplate()}>
            {t('areas.template')}
          </Button>
          <label className="grid gap-1 text-sm">
            {t('areas.file')}
            <input
              type="file"
              accept=".xlsx,.csv"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null)
                setReport(null)
              }}
            />
          </label>
        </div>
        {report ? (
          <div className="grid gap-1 rounded-md border border-line p-3">
            <p className="m-0 text-sm font-medium">
              {t('areas.report', {
                rows: n(report.rows),
                create: n(report.create),
                update: n(report.update),
              })}
            </p>
            {report.errors.length > 0 ? (
              <ul className="m-0 pl-5 text-sm text-bad">
                {report.errors.slice(0, 50).map((e) => (
                  <li key={e.row}>
                    {t('areas.row', { row: n(e.row) })}: {rowProblemText(e, lang)}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}
        {message ? (
          <p role="alert" className="m-0 text-bad">
            {message}
          </p>
        ) : null}
        <section className="grid gap-1">
          <h4 className="m-0 text-sm font-semibold">{t('areas.batches')}</h4>
          {(batches.data ?? []).length === 0 ? (
            <p className="m-0 text-sm text-muted">{t('areas.noBatches')}</p>
          ) : (
            <ul className="m-0 grid list-none gap-1 p-0 text-sm">
              {(batches.data ?? []).slice(0, 5).map((b) => (
                <li key={b.id} className="flex items-center justify-between gap-2">
                  <span>
                    {b.file_name} · +{n(b.created_count)} / ~{n(b.updated_count)} ·{' '}
                    {t(`areas.batchStatus.${b.status}`)}
                  </span>
                  {b.status === 'APPLIED' ? (
                    <Button
                      variant="ghost"
                      disabled={rollback.isPending}
                      onClick={() =>
                        rollback.mutate(b.id, {
                          onSuccess: () => toast.success(t('areas.rolledBack')),
                          onError: (e) => setMessage(apiError(e)),
                        })
                      }
                    >
                      {t('areas.rollback')}
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </section>
        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>
            {tc('action.cancel')}
          </Button>
          <Button variant="ghost" disabled={!file || imp.isPending} onClick={() => run(true)}>
            {t('areas.dryRun')}
          </Button>
          <Button
            disabled={!file || !report || report.errors.length > 0 || imp.isPending}
            onClick={() => run(false)}
          >
            {t('areas.applyImport')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

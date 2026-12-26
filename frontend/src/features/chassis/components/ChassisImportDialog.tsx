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
  downloadChassisTemplate,
  useChassisBatches,
  useImportChassis,
  useRollbackChassisBatch,
  type ImportReport,
} from '../api/chassisApi'

/** A manufacturer's Excel/CSV list: template, dry run, apply, and rolling a batch back. */
export function ChassisImportDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const imp = useImportChassis()
  const batches = useChassisBatches()
  const rollback = useRollbackChassisBatch()
  const [file, setFile] = useState<File | null>(null)
  const [createMissing, setCreateMissing] = useState(false)
  const [report, setReport] = useState<ImportReport | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const n = (v: number) => formatNumber(v, lang)

  const run = (dry: boolean) => {
    if (!file) return
    setMessage(null)
    imp.mutate(
      { file, dry_run: dry, create_missing: createMissing },
      {
        onSuccess: (r) => {
          setReport(r)
          if (!dry) toast.success(t('chassis.import.done', { count: n(r.create) }))
        },
        onError: (e) => setMessage(apiError(e)),
      },
    )
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{t('chassis.import.title')}</DialogTitle>
          <DialogDescription>{t('chassis.import.hint')}</DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="ghost" onClick={() => void downloadChassisTemplate()}>
            {t('chassis.import.template')}
          </Button>
          <label className="grid gap-1 text-sm">
            {t('chassis.import.file')}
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
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={createMissing}
            onChange={(e) => {
              setCreateMissing(e.target.checked)
              setReport(null)
            }}
          />
          {t('chassis.import.createMissing')}
        </label>
        {report ? (
          <div className="grid gap-1 rounded-md border border-line p-3">
            <p className="m-0 text-sm font-medium">
              {t('chassis.import.report', { rows: n(report.rows), create: n(report.create) })}
            </p>
            {report.new_manufacturers.length > 0 ? (
              <p className="m-0 text-sm">
                {t('chassis.import.newMakers', { names: report.new_manufacturers.join(', ') })}
              </p>
            ) : null}
            {report.errors.length > 0 ? (
              <ul className="m-0 pl-5 text-sm text-bad">
                {report.errors.slice(0, 50).map((e) => (
                  <li key={e.row}>
                    {t('chassis.import.row', { row: n(e.row) })}: {rowProblemText(e, lang)}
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
          <h4 className="m-0 text-sm font-semibold">{t('chassis.import.batches')}</h4>
          {(batches.data ?? []).length === 0 ? (
            <p className="m-0 text-sm text-muted">{t('chassis.import.noBatches')}</p>
          ) : (
            <ul className="m-0 grid list-none gap-1 p-0 text-sm">
              {(batches.data ?? []).slice(0, 5).map((b) => (
                <li key={b.id} className="flex items-center justify-between gap-2">
                  <span>
                    {b.file_name} · {n(b.created_count)} · {t(`chassis.import.status.${b.status}`)}
                  </span>
                  {b.status === 'APPLIED' ? (
                    <Button
                      variant="ghost"
                      disabled={rollback.isPending}
                      onClick={() =>
                        rollback.mutate(b.id, {
                          onSuccess: () => toast.success(t('chassis.import.rolledBack')),
                          onError: (e) => setMessage(apiError(e)),
                        })
                      }
                    >
                      {t('chassis.import.rollback')}
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </section>
        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>
            {t('masters.cancel')}
          </Button>
          <Button variant="ghost" disabled={!file || imp.isPending} onClick={() => run(true)}>
            {t('chassis.import.dryRun')}
          </Button>
          <Button
            disabled={
              !file || !report || report.errors.length > 0 || !!report.batch_id || imp.isPending
            }
            onClick={() => run(false)}
          >
            {t('chassis.import.apply')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

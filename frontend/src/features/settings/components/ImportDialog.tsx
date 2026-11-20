import { useRef, useState, type ChangeEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { ApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { uploadFile } from '@/shared/files/upload'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { useCalendarActions } from '../api/settingsApi'
import type { ImportReport } from '../types'

/** Upload a CSV, check it line by line, and only then import it (all or nothing). */
export function ImportDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation('settings')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const actions = useCalendarActions()
  const input = useRef<HTMLInputElement>(null)
  const [fileId, setFileId] = useState<string | null>(null)
  const [report, setReport] = useState<ImportReport | null>(null)
  const [reason, setReason] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const reset = () => {
    setFileId(null)
    setReport(null)
    setReason('')
    setMessage(null)
    if (input.current) input.current.value = ''
  }
  const close = () => {
    reset()
    onClose()
  }

  const pick = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setBusy(true)
    setMessage(null)
    setReport(null)
    try {
      const uploaded = await uploadFile({ file, purpose: 'IMPORT' })
      setFileId(uploaded.id)
      setReport(await actions.importCsv(uploaded.id, false, ''))
    } catch (err) {
      // a refused file (columns, size, type) or a failed upload
      const data = err instanceof ApiError && err.code === 'CSV_INVALID' ? 'columns' : null
      setMessage(data ? t('calendar.import.csvInvalid.columns') : apiError(err))
    } finally {
      setBusy(false)
    }
  }

  const commit = async () => {
    if (!fileId) return
    setBusy(true)
    setMessage(null)
    try {
      await actions.importCsv(fileId, true, reason.trim())
      toast.success(t('calendar.import.done'))
      close()
    } catch (err) {
      setMessage(apiError(err))
    } finally {
      setBusy(false)
    }
  }

  const clean = report !== null && report.errors === 0

  return (
    <Dialog open={open} onOpenChange={(o) => !o && close()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{t('calendar.import.title')}</DialogTitle>
          <DialogDescription>{t('calendar.import.intro')}</DialogDescription>
        </DialogHeader>
        <label className="grid gap-1 text-sm">
          {t('calendar.import.choose')}
          <input ref={input} type="file" accept=".csv,text/csv" onChange={(e) => void pick(e)} />
        </label>
        {busy && report === null ? <p role="status">{t('calendar.import.checking')}</p> : null}
        {report ? (
          <section className="grid gap-2">
            <p className="m-0 text-sm font-semibold">
              {t('calendar.import.summary', {
                create: formatNumber(report.counts.create, lang),
                update: formatNumber(report.counts.update, lang),
                remove: formatNumber(report.counts.remove, lang),
                unchanged: formatNumber(report.counts.unchanged, lang),
              })}
            </p>
            {report.errors > 0 ? (
              <p role="alert" className="m-0 text-bad">
                {t('calendar.import.errorsFound', { count: formatNumber(report.errors, lang) })}
              </p>
            ) : null}
            <div className="max-h-72 overflow-auto rounded-lg border border-line">
              <table className="w-full border-collapse text-sm">
                <thead>
                  <tr className="text-left">
                    <th className="p-2">{t('calendar.import.columns.line')}</th>
                    <th className="p-2">{t('calendar.import.columns.date')}</th>
                    <th className="p-2">{t('calendar.import.columns.working')}</th>
                    <th className="p-2">{t('calendar.import.columns.action')}</th>
                    <th className="p-2">{t('calendar.import.columns.errors')}</th>
                  </tr>
                </thead>
                <tbody>
                  {report.rows.map((r) => (
                    <tr key={r.line} data-status={r.status} className="border-t border-line">
                      <td className="p-2">{formatNumber(r.line, lang)}</td>
                      <td className="p-2">{r.date}</td>
                      <td className="p-2">
                        {r.is_working_day === null ? '—' : t(r.is_working_day ? 'yes' : 'no')}
                      </td>
                      <td className="p-2">
                        {r.action ? (
                          <StatusChip variant="neutral">
                            {t(`calendar.import.actions.${r.action}`)}
                          </StatusChip>
                        ) : null}
                      </td>
                      <td className="p-2 text-bad">
                        {r.errors
                          .map((e) => t(`calendar.import.errors.${e}`, { defaultValue: e }))
                          .join(' · ')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {clean ? (
              <TextField
                label={t('calendar.import.reason')}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            ) : null}
          </section>
        ) : null}
        {message ? (
          <p role="alert" className="m-0 text-bad">
            {message}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="ghost" onClick={close}>
            {tc('action.cancel')}
          </Button>
          <Button disabled={!clean || !reason.trim() || busy} onClick={() => void commit()}>
            {t('calendar.import.commit')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

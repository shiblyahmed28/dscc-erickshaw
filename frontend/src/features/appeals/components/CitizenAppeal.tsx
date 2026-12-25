import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field } from '@/features/iam/components/fields'
import { openPdf } from '@/features/fitness/api/fitnessApi'
import { useApiError } from '@/shared/api/useApiError'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCitizenAppeal, useFileCitizenAppeal } from '../api/appealApi'
import { daysLeft } from '../lib/days'

/** Citizen portal, rejected application: the letter, the appeal deadline and the appeal form. */
export function CitizenAppeal({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('appeals')
  const lang = useLang()
  const apiError = useApiError()
  const q = useCitizenAppeal(applicationId)
  const file = useFileCitizenAppeal(applicationId)
  const [grounds, setGrounds] = useState('')
  const [files, setFiles] = useState<string[]>([])
  const [error, setError] = useState<string | null>(null)
  const s = q.data
  if (!s || (!s.deadline && !s.appeal)) return null
  const link = (path: string) => void openPdf(path).catch((e: unknown) => toast.error(apiError(e)))
  const reason = (lang === 'bn' ? s.reason_bn : s.reason_en) || s.reason_bn || s.reason_en
  const left = s.deadline ? daysLeft(s.deadline) : 0
  return (
    <section
      aria-label={t('citizen.title')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
    >
      <h3 className="m-0 text-sm font-semibold">{t('citizen.title')}</h3>
      {reason ? (
        <p className="m-0 whitespace-pre-wrap text-sm">
          <span className="font-semibold">{t('citizen.reason')}:</span> {reason}
        </p>
      ) : null}
      {s.has_rejection_letter ? (
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          onClick={() => link(`/citizen/applications/${applicationId}/letters/rejection/`)}
        >
          {t('citizen.letter')}
        </Button>
      ) : null}
      {s.appeal ? (
        <div className="grid gap-2">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span dir="ltr">{s.appeal.appeal_no}</span>
            {s.appeal.decision ? (
              <StatusChip variant={s.appeal.decision === 'OVERTURNED' ? 'good' : 'critical'}>
                {t(`citizen.decision.${s.appeal.decision}`)}
              </StatusChip>
            ) : (
              <StatusChip variant="warning">{t('citizen.waiting')}</StatusChip>
            )}
          </div>
          {s.appeal.decision_note ? (
            <p className="m-0 whitespace-pre-wrap text-sm">{s.appeal.decision_note}</p>
          ) : null}
          {s.appeal.has_letter ? (
            <Button
              variant="outline"
              className="min-h-11 justify-self-start"
              onClick={() => link(`/citizen/applications/${applicationId}/letters/appeal/`)}
            >
              {t('citizen.appealLetter')}
            </Button>
          ) : null}
        </div>
      ) : s.can_appeal && s.deadline ? (
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            setError(null)
            file
              .mutateAsync({ grounds: grounds.trim(), file_ids: files })
              .then(() => toast.success(t('citizen.filed')))
              .catch((err: unknown) => setError(apiError(err)))
          }}
        >
          <p className="m-0 text-sm">
            {t('citizen.deadline', {
              date: formatDate(s.deadline, lang),
              days: formatNumber(Math.max(left, 0), lang),
            })}
          </p>
          <Field label={t('citizen.grounds')}>
            {(id) => (
              <textarea
                id={id}
                rows={4}
                value={grounds}
                onChange={(e) => setGrounds(e.target.value)}
                className="w-full rounded-md border border-line bg-surface p-2 text-ink"
              />
            )}
          </Field>
          <FileUpload
            purpose="APPLICATION_DOC"
            endpoint="/citizen/files/"
            onUploaded={(f) => setFiles((x) => [...x, f.id])}
          />
          {files.length > 0 ? (
            <p className="m-0 text-xs text-muted">
              {t('citizen.files', { n: formatNumber(files.length, lang) })}
            </p>
          ) : null}
          {error ? (
            <p role="alert" className="m-0 text-sm text-bad">
              {error}
            </p>
          ) : null}
          <Button
            type="submit"
            className="min-h-11 justify-self-start"
            disabled={!grounds.trim() || file.isPending}
          >
            {t('citizen.file')}
          </Button>
        </form>
      ) : (
        <p className="m-0 text-sm text-muted">{t('citizen.closed')}</p>
      )}
    </section>
  )
}

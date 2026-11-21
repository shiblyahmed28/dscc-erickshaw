import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  useAddReturnedDocument,
  useAnswerClarification,
  useResubmitApplication,
} from '../api/citizenApi'
import type { CitizenApplication } from '../types'

const DOC_TYPES = ['NID_COPY', 'PHOTO', 'FITNESS_CERT', 'BUET_CLEARANCE', 'INSURANCE', 'OTHER']

function QuestionCard({
  app,
  id,
  question,
}: {
  app: CitizenApplication
  id: string
  question: string
}) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  const apiError = useApiError()
  const answer = useAnswerClarification(app.id)
  const [text, setText] = useState('')
  const [files, setFiles] = useState<string[]>([])
  return (
    <form
      aria-label={t('question.title')}
      className="grid gap-3 rounded-xl border border-warn bg-warn/10 p-4"
      onSubmit={(e) => {
        e.preventDefault()
        answer
          .mutateAsync({ clarificationId: id, answer: text.trim(), fileIds: files })
          .then(() => toast.success(t('question.sent')))
          .catch((err: unknown) => toast.error(apiError(err)))
      }}
    >
      <h3 className="m-0 text-sm font-semibold">{t('question.title')}</h3>
      <p className="m-0">{question}</p>
      <Field label={t('question.answer')}>
        {(fid) => (
          <textarea
            id={fid}
            rows={3}
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="w-full rounded-md border border-line bg-surface p-2 text-ink"
          />
        )}
      </Field>
      <div className="grid gap-1">
        <span className="text-sm">{t('question.attach')}</span>
        <FileUpload
          purpose="APPLICATION_DOC"
          endpoint="/citizen/files/"
          onUploaded={(f) => setFiles((l) => [...l, f.id])}
        />
        {files.length > 0 ? (
          <span className="text-xs text-muted">
            {t('question.attached', { count: formatNumber(files.length, lang) })}
          </span>
        ) : null}
      </div>
      <Button type="submit" className="min-h-12" disabled={text.trim() === '' || answer.isPending}>
        {t('question.send')}
      </Button>
    </form>
  )
}

/** Questions from the office, and, after a return, the reason, new documents and "Resubmit". */
export function ReturnedAndQuestions({ app }: { app: CitizenApplication }) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  const apiError = useApiError()
  const add = useAddReturnedDocument(app.id)
  const resubmit = useResubmitApplication(app.id)
  const [docType, setDocType] = useState('NID_COPY')
  const [note, setNote] = useState('')
  const [added, setAdded] = useState(0)
  return (
    <>
      {app.open_clarifications.map((c) => (
        <QuestionCard key={c.id} app={app} id={c.id} question={c.question} />
      ))}
      {app.can_resubmit ? (
        <section
          aria-label={t('returned.title')}
          className="grid gap-3 rounded-xl border border-warn bg-warn/10 p-4"
        >
          <h3 className="m-0 text-sm font-semibold">{t('returned.title')}</h3>
          <p className="m-0">{app.return_reason || t('returned.noReason')}</p>
          <p className="m-0 text-sm text-muted">{t('returned.help')}</p>
          <Field label={t('returned.docType')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
              >
                {DOC_TYPES.map((d) => (
                  <option key={d} value={d}>
                    {t(`returned.doc.${d}`)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <FileUpload
            purpose="APPLICATION_DOC"
            endpoint="/citizen/files/"
            onUploaded={(f) =>
              add
                .mutateAsync({ docType, fileId: f.id })
                .then(() => setAdded((n) => n + 1))
                .catch((e: unknown) => toast.error(apiError(e)))
            }
          />
          {added > 0 ? (
            <p role="status" className="m-0 text-xs text-muted">
              {t('returned.added', { count: formatNumber(added, lang) })}
            </p>
          ) : null}
          <Field label={t('returned.note')}>
            {(id) => (
              <textarea
                id={id}
                rows={2}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                className="w-full rounded-md border border-line bg-surface p-2 text-ink"
              />
            )}
          </Field>
          <Button
            className="min-h-12"
            disabled={resubmit.isPending}
            onClick={() =>
              resubmit
                .mutateAsync(note.trim())
                .then(() => toast.success(t('returned.done')))
                .catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('returned.resubmit')}
          </Button>
        </section>
      ) : null}
    </>
  )
}

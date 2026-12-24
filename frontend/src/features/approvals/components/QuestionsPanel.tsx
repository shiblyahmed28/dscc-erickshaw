import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Eye } from 'lucide-react'
import { toast } from 'sonner'
import { Field } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { DocumentViewer, type ViewerItem } from '@/shared/files/DocumentViewer'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useAnswerForApplicant, useWorkflowProgress } from '../api/approvalApi'
import type { WorkflowProgress } from '../types'

type Question = WorkflowProgress['clarifications'][number]

/** The counter writes down the answer of an applicant who came in person. */
function CounterAnswer({ applicationId, question }: { applicationId: string; question: Question }) {
  const { t } = useTranslation('approvals')
  const apiError = useApiError()
  const save = useAnswerForApplicant(applicationId)
  const [text, setText] = useState('')
  return (
    <form
      className="grid gap-2"
      onSubmit={(e) => {
        e.preventDefault()
        save
          .mutateAsync({ id: question.id, answer: text.trim() })
          .then(() => toast.success(t('questions.saved')))
          .catch((err: unknown) => toast.error(apiError(err)))
      }}
    >
      <Field label={t('questions.counterAnswer')}>
        {(id) => (
          <textarea
            id={id}
            rows={2}
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="w-full rounded-md border border-line bg-surface p-2 text-ink"
          />
        )}
      </Field>
      <Button
        type="submit"
        variant="outline"
        className="min-h-11 justify-self-start"
        disabled={text.trim() === '' || save.isPending}
      >
        {t('questions.save')}
      </Button>
    </form>
  )
}

/** What the office asked the applicant and what was answered, with the files sent along. Nothing
 * is shown when nothing was asked. */
export function QuestionsPanel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  const progress = useWorkflowProgress(applicationId)
  const [open, setOpen] = useState<number | null>(null)
  const rows = progress.data?.clarifications ?? []
  if (rows.length === 0) return null
  const items: ViewerItem[] = rows.flatMap((q) =>
    q.answer_files.map((fileId, i) => ({
      fileId,
      label: t('questions.file', { n: formatNumber(i + 1, lang) }),
    })),
  )
  return (
    <section
      aria-label={t('questions.title')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
    >
      <h3 className="m-0 text-sm font-semibold">{t('questions.title')}</h3>
      <ul className="m-0 grid list-none gap-3 p-0">
        {rows.map((q) => (
          <li key={q.id} className="grid gap-1">
            <p className="m-0">
              <strong>{q.question}</strong>{' '}
              <span className="text-xs text-muted">{formatDateTime(q.asked_at, lang)}</span>
            </p>
            {q.answered_at ? (
              <>
                <p className="m-0 whitespace-pre-line">
                  {q.answer}{' '}
                  <span className="text-xs text-muted">{formatDateTime(q.answered_at, lang)}</span>
                </p>
                <span className="flex flex-wrap gap-2">
                  {q.answer_files.map((fileId) => {
                    const at = items.findIndex((x) => x.fileId === fileId)
                    return (
                      <Button
                        key={fileId}
                        size="sm"
                        variant="outline"
                        className="min-h-11"
                        onClick={() => setOpen(at)}
                      >
                        <Eye aria-hidden /> {items[at]?.label}
                      </Button>
                    )
                  })}
                </span>
              </>
            ) : (
              <>
                <StatusChip variant="warning">{t('questions.waiting')}</StatusChip>
                <Can perm="application.create_counter">
                  <CounterAnswer applicationId={applicationId} question={q} />
                </Can>
              </>
            )}
          </li>
        ))}
      </ul>
      <DocumentViewer items={items} index={open} onIndex={setOpen} />
    </section>
  )
}

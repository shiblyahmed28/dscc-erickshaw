import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Eye } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { Field } from '@/features/iam/components/fields'
import { openPdf } from '@/features/fitness/api/fitnessApi'
import { useApiError } from '@/shared/api/useApiError'
import { RecordLink } from '@/shared/auth/RecordLink'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { DocumentViewer, type ViewerItem } from '@/shared/files/DocumentViewer'
import { formatDate, formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useAppeal, useDecideAppeal } from '../api/appealApi'

/** `/appeals/:id`: the rejection, the grounds, and (for a senior user) the decision. */
export default function AppealDecisionPage() {
  const { t } = useTranslation('appeals')
  const lang = useLang()
  const apiError = useApiError()
  const { id } = useParams()
  const q = useAppeal(id)
  const decide = useDecideAppeal(id ?? '')
  const [note, setNote] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [open, setOpen] = useState<number | null>(null)
  /** Final either way, so it is asked once more (B-146). */
  const [asked, setAsked] = useState<'UPHELD' | 'OVERTURNED' | null>(null)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const a = q.data
  const who = (n: { bn: string; en: string } | null) =>
    n ? (lang === 'bn' ? n.bn : n.en || n.bn) : '—'
  const papers: ViewerItem[] = a.file_ids.map((fileId, i) => ({
    fileId,
    label: t('paper', { n: formatNumber(i + 1, lang) }),
  }))
  const run = (decision: 'UPHELD' | 'OVERTURNED') => {
    setError(null)
    decide
      .mutateAsync({ decision, note: note.trim() })
      .then(() => {
        setAsked(null)
        toast.success(t(`done.${decision}`))
      })
      .catch((e: unknown) => setError(apiError(e)))
  }
  return (
    <div className="grid max-w-3xl gap-4">
      <PageHeader
        title={`${t('appeal')} ${a.appeal_no}`}
        subtitle={`${a.application_no} · ${who(a.owner_name)}`}
        actions={
          <Button asChild variant="outline">
            <Link to="/appeals">{t('back')}</Link>
          </Button>
        }
      />
      <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
        <h3 className="m-0 text-sm font-semibold">{t('rejection')}</h3>
        <p className="m-0 text-sm">
          {t('application')}:{' '}
          <RecordLink to={`/applications/${a.application_id}`} className="font-medium underline">
            {a.application_no}
          </RecordLink>
        </p>
        <p className="m-0 text-sm">{a.reason_bn}</p>
        <p className="m-0 text-sm text-muted">{a.reason_en}</p>
        <p className="m-0 text-xs text-muted">
          {t('rejectedBy')}: {who(a.rejected_by_name)}
        </p>
      </section>
      <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
        <h3 className="m-0 text-sm font-semibold">{t('grounds')}</h3>
        <p className="m-0 whitespace-pre-wrap text-sm">{a.grounds}</p>
        {papers.length > 0 ? (
          <span className="flex flex-wrap gap-2">
            {papers.map((p, i) => (
              <Button
                key={p.fileId}
                size="sm"
                variant="outline"
                className="min-h-11"
                onClick={() => setOpen(i)}
              >
                <Eye aria-hidden /> {p.label}
              </Button>
            ))}
          </span>
        ) : null}
        <DocumentViewer items={papers} index={open} onIndex={setOpen} />
        <p className="m-0 text-xs text-muted">
          {t('filedOn', { date: formatDate(a.filed_on, lang) })} ·{' '}
          {t('deadline', { date: formatDate(a.appeal_deadline, lang) })}
        </p>
      </section>
      {a.decision ? (
        <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
          <div className="flex flex-wrap items-center gap-2">
            <StatusChip variant={a.decision === 'UPHELD' ? 'critical' : 'good'}>
              {t(`decision.${a.decision}`)}
            </StatusChip>
            <span className="text-sm">
              {who(a.decided_by_name)} · {a.decided_at ? formatDateTime(a.decided_at, lang) : ''}
            </span>
          </div>
          <p className="m-0 whitespace-pre-wrap text-sm">{a.decision_note}</p>
          {a.has_letter ? (
            <Button
              variant="outline"
              className="min-h-11 justify-self-start"
              onClick={() =>
                void openPdf(`/workflow/appeals/${a.id}/letter/`).catch((e: unknown) =>
                  toast.error(apiError(e)),
                )
              }
            >
              {t('letter')}
            </Button>
          ) : null}
        </section>
      ) : a.can_decide ? (
        <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
          <h3 className="m-0 text-sm font-semibold">{t('decide')}</h3>
          <Field label={t('note')} hint={t('noteHint')}>
            {(fid) => (
              <textarea
                id={fid}
                rows={4}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                className="w-full rounded-md border border-line bg-surface p-2 text-ink"
              />
            )}
          </Field>
          <div className="flex flex-wrap gap-2">
            <Button
              className="min-h-11"
              disabled={!note.trim() || decide.isPending}
              onClick={() => setAsked('OVERTURNED')}
            >
              {t('overturn')}
            </Button>
            <Button
              variant="outline"
              className="min-h-11"
              disabled={!note.trim() || decide.isPending}
              onClick={() => setAsked('UPHELD')}
            >
              {t('uphold')}
            </Button>
          </div>
          {asked ? (
            <ConfirmDialog
              open
              title={t(asked === 'UPHELD' ? 'uphold' : 'overturn')}
              description={t(`confirm.${asked}`)}
              confirmLabel={t(asked === 'UPHELD' ? 'uphold' : 'overturn')}
              destructive={asked === 'UPHELD'}
              confirmDisabled={decide.isPending}
              error={error}
              onConfirm={() => run(asked)}
              onCancel={() => {
                setAsked(null)
                setError(null)
              }}
            />
          ) : null}
        </section>
      ) : (
        <p role="status" className="m-0 text-sm text-muted">
          {t('cannotDecide')}
        </p>
      )}
    </div>
  )
}

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { selectClass } from '@/features/iam/components/fields'
import { PhotoThumb } from '../components/PhotoThumb'
import {
  type Stage,
  type VerifyDecision,
  useDecide,
  useDecideModel,
  usePendingModels,
  useReviewBatches,
  useReviewRows,
  useVerify,
} from '../api/reviewApi'

function Panel({ stage }: { stage: Stage }) {
  const { t, i18n } = useTranslation('manufacturer')
  const apiError = useApiError()
  const [batch, setBatch] = useState('')
  const [picked, setPicked] = useState<string[]>([])
  const [note, setNote] = useState('')
  const batches = useReviewBatches(stage)
  const rows = useReviewRows(stage, batch)
  const verify = useVerify()
  const decide = useDecide()
  const bn = i18n.language === 'bn'

  if (batches.isPending || rows.isPending) return <LoadingState />
  if (batches.isError || rows.isError) {
    return (
      <ErrorState
        onRetry={() => {
          void batches.refetch()
          void rows.refetch()
        }}
      />
    )
  }
  const list = rows.data.results
  const all = list.length > 0 && picked.length === list.length
  const toggle = (id: string) =>
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]))
  const after = (msg: string) => {
    toast.success(msg)
    setPicked([])
    setNote('')
  }
  const fail = (e: unknown) => toast.error(apiError(e))
  const doVerify = (decision: VerifyDecision) =>
    void verify
      .mutateAsync({ decision, chassis: picked, note })
      .then(() => after(t(`review.done.${decision}`)))
      .catch(fail)
  const doDecide = (approve: boolean) =>
    void decide
      .mutateAsync({ approve, chassis: picked, note })
      .then(() => after(t(approve ? 'review.done.APPROVED' : 'review.done.DISAPPROVED')))
      .catch(fail)
  const busy = verify.isPending || decide.isPending
  const none = picked.length === 0
  const needsNote = note.trim() === ''

  return (
    <div className="grid gap-4">
      <label className="grid max-w-md gap-1 text-sm">
        {t('review.batch')}
        <select
          className={selectClass}
          value={batch}
          onChange={(e) => {
            setBatch(e.target.value)
            setPicked([])
          }}
        >
          <option value="">{t('review.allBatches')}</option>
          {batches.data.results.map((b) => (
            <option key={b.id} value={b.id}>
              {b.batch_no} · {bn ? b.manufacturer_name_bn : b.manufacturer_name_en} ·{' '}
              {t('review.waiting', { count: b.waiting })}
            </option>
          ))}
        </select>
      </label>
      {list.length === 0 ? (
        <EmptyState title={t(`review.empty.${stage}`)} />
      ) : (
        <>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-5"
              checked={all}
              onChange={() => setPicked(all ? [] : list.map((c) => c.id))}
            />
            {t('review.selectAll', { count: list.length })}
          </label>
          <ul className="m-0 grid list-none gap-2 p-0">
            {list.map((c) => (
              <li
                key={c.id}
                data-testid="review-row"
                className="grid gap-1 rounded-2xl border border-line bg-surface p-3"
              >
                <label className="flex flex-wrap items-center gap-3">
                  <input
                    type="checkbox"
                    className="size-5"
                    aria-label={c.chassis_no}
                    checked={picked.includes(c.id)}
                    onChange={() => toggle(c.id)}
                  />
                  <strong className="font-mono">{c.chassis_no}</strong>
                  <span className="text-sm">
                    {c.motor_no} · {c.model || '—'} · {c.seat_capacity} {t('chassis.seats')}
                  </span>
                  <span className="text-sm">
                    {bn ? c.manufacturer_name_bn : c.manufacturer_name_en}
                  </span>
                  <span className="text-sm">{t('review.photos', { count: c.photos.length })}</span>
                </label>
                <div className="flex flex-wrap gap-2" data-testid="review-photos">
                  {c.photos.map((p) => (
                    <PhotoThumb
                      key={p.id}
                      fileId={p.file}
                      alt={`${c.chassis_no} ${t(`photo.${p.view}`)}`}
                      className="size-20 rounded-md object-cover"
                    />
                  ))}
                </div>
                {c.review_note ? (
                  <p className="m-0 text-sm text-ink-muted">
                    {t('review.earlierNote')}: {c.review_note}
                  </p>
                ) : null}
              </li>
            ))}
          </ul>
          <label className="grid gap-1 text-sm">
            {t('review.note')}
            <textarea
              rows={2}
              maxLength={500}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="w-full rounded-md border border-line bg-surface p-2 text-ink"
            />
          </label>
          <div className="flex flex-wrap gap-2">
            {stage === 'verify' ? (
              <>
                <Button
                  className="min-h-11"
                  disabled={none || busy}
                  onClick={() => doVerify('VERIFIED')}
                >
                  {t('review.verify')}
                </Button>
                <Button
                  variant="outline"
                  className="min-h-11"
                  disabled={none || busy || needsNote}
                  onClick={() => doVerify('RETURNED')}
                >
                  {t('review.return')}
                </Button>
                <Button
                  variant="outline"
                  className="min-h-11"
                  disabled={none || busy || needsNote}
                  onClick={() => doVerify('REJECTED')}
                >
                  {t('review.reject')}
                </Button>
              </>
            ) : (
              <>
                <Button className="min-h-11" disabled={none || busy} onClick={() => doDecide(true)}>
                  {t('review.approve')}
                </Button>
                <Button
                  variant="outline"
                  className="min-h-11"
                  disabled={none || busy || needsNote}
                  onClick={() => doDecide(false)}
                >
                  {t('review.disapprove')}
                </Button>
              </>
            )}
          </div>
          <p className="m-0 text-sm text-ink-muted">{t('review.reasonHint')}</p>
        </>
      )}
    </div>
  )
}

/** Models a manufacturer added wait here until DSCC approves or rejects them (X1.1). */
function ModelsPanel() {
  const { t, i18n } = useTranslation('manufacturer')
  const apiError = useApiError()
  const models = usePendingModels()
  const decide = useDecideModel()
  const [notes, setNotes] = useState<Record<string, string>>({})
  if (models.isPending) return <LoadingState />
  if (models.isError) return <ErrorState onRetry={() => void models.refetch()} />
  const list = models.data.results
  if (list.length === 0) return <EmptyState title={t('review.modelsEmpty')} />
  const bn = i18n.language === 'bn'
  const act = (id: string, approve: boolean) =>
    void decide
      .mutateAsync({ id, approve, note: notes[id] ?? '' })
      .then(() => toast.success(t(approve ? 'review.modelApproved' : 'review.modelRejected')))
      .catch((e: unknown) => toast.error(apiError(e)))
  return (
    <ul className="m-0 grid list-none gap-3 p-0">
      {list.map((m) => {
        const note = notes[m.id] ?? ''
        return (
          <li key={m.id} className="grid gap-2 rounded-2xl border border-line bg-surface p-3">
            <p className="m-0 font-semibold">
              {m.model_name} · {bn ? m.manufacturer_name_bn : m.manufacturer_name_en} (
              {t('review.modelSeats', { count: m.seats })})
            </p>
            <label className="grid gap-1 text-sm">
              {t('review.modelNote')}
              <input
                className={selectClass}
                value={note}
                onChange={(e) => setNotes((n) => ({ ...n, [m.id]: e.target.value }))}
              />
            </label>
            <div className="flex flex-wrap gap-2">
              <Button
                className="min-h-11"
                disabled={decide.isPending}
                onClick={() => act(m.id, true)}
              >
                {t('review.modelApprove')}
              </Button>
              <Button
                variant="outline"
                className="min-h-11"
                disabled={decide.isPending || note.trim() === ''}
                onClick={() => act(m.id, false)}
              >
                {t('review.modelReject')}
              </Button>
            </div>
          </li>
        )
      })}
    </ul>
  )
}

/** DSCC's review of the manufacturers' submitted chassis: verification officers first, then the CRO. */
export default function ChassisReviewPage() {
  const { t } = useTranslation('manufacturer')
  const access = useAccess()
  const stages: Stage[] = []
  if (access.has('chassis.verify')) stages.push('verify')
  if (access.has('chassis.approve')) stages.push('approve')
  if (access.has('model.review')) stages.push('models')
  const [stage, setStage] = useState<Stage | null>(null)
  const current = stage && stages.includes(stage) ? stage : stages[0]
  return (
    <div className="grid gap-4">
      <PageHeader title={t('review.title')} subtitle={t('review.subtitle')} />
      {current ? (
        <>
          {stages.length > 1 ? (
            <div role="tablist" className="flex gap-2">
              {stages.map((s) => (
                <Button
                  key={s}
                  role="tab"
                  aria-selected={s === current}
                  variant={s === current ? 'default' : 'outline'}
                  className="min-h-11"
                  onClick={() => setStage(s)}
                >
                  {t(`review.stage.${s}`)}
                </Button>
              ))}
            </div>
          ) : null}
          {current === 'models' ? <ModelsPanel /> : <Panel key={current} stage={current} />}
        </>
      ) : (
        <EmptyState title={t('review.noAccess')} />
      )}
    </div>
  )
}

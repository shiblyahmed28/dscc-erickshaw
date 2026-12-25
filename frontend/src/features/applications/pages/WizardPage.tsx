import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useDraft, useSaveStep, useSubmitDraft } from '../api/applicationApi'
import { DocumentsStep } from '../components/steps/DocumentsStep'
import { DriversStep } from '../components/steps/DriversStep'
import { OwnerStep } from '../components/steps/OwnerStep'
import { ReviewStep } from '../components/steps/ReviewStep'
import { VehicleStep } from '../components/steps/VehicleStep'
import { ZoneGarageStep } from '../components/steps/ZoneGarageStep'
import { STEP_ORDER, type Draft, type FormData, type StepName } from '../types'

const AUTOSAVE_MS = 30_000
const isStep = (s: string | undefined): s is StepName => STEP_ORDER.includes(s as StepName)

function Wizard({ draft, step }: { draft: Draft; step: StepName }) {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const save = useSaveStep(draft.id)
  const submit = useSubmitDraft(draft.id)
  const [local, setLocal] = useState<Partial<Record<StepName, FormData>>>({})
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [savedAt, setSavedAt] = useState<string | null>(null)
  const index = STEP_ORDER.indexOf(step)
  const info = draft.steps[step]
  const value = local[step] ?? ((draft.form_data[step] as FormData | undefined) || {})
  const dirty = step in local
  const digits = (v: number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))

  const latest = useRef({ local, step, saving: false })
  useEffect(() => {
    latest.current = { local, step, saving: save.isPending }
  })

  // Saves run one after another: several uploads or clicks in quick succession must reach the
  // server in the order they were made, and a save that finishes must not discard edits that were
  // made while it was in flight (an older reply used to overwrite the newer local data).
  const chain = useRef<Promise<unknown>>(Promise.resolve())
  const persist = useCallback(
    (target: StepName, data: FormData): Promise<boolean> => {
      const run = async (): Promise<boolean> => {
        try {
          const res = await save.mutateAsync({ step: target, data })
          setLocal((l) =>
            l[target] === data
              ? Object.fromEntries(Object.entries(l).filter(([k]) => k !== target))
              : l,
          )
          setSavedAt(new Date().toISOString())
          return res.valid
        } catch (e) {
          toast.error(apiError(e))
          return false
        }
      }
      const queued = chain.current.then(run, run)
      chain.current = queued
      return queued
    },
    [save, apiError],
  )

  // autosave the open step every 30 seconds while it has unsaved edits
  useEffect(() => {
    const timer = setInterval(() => {
      const { local: l, step: s, saving } = latest.current
      if (!saving && s in l) void persist(s, l[s] as FormData)
    }, AUTOSAVE_MS)
    return () => clearInterval(timer)
  }, [persist])

  const onChange = (data: FormData, opts?: { save?: boolean }) => {
    setLocal((l) => ({ ...l, [step]: data }))
    if (opts?.save) void persist(step, data)
  }

  const reachable = (target: number): boolean =>
    target <= index || STEP_ORDER.slice(0, target).every((s) => draft.steps[s]?.valid)

  const go = (target: StepName) => void navigate(`/applications/drafts/${draft.id}/${target}`)

  const next = async () => {
    const ok = await persist(step, value)
    const target = STEP_ORDER[index + 1]
    if (ok && target) go(target)
  }

  const finish = async () => {
    setSubmitError(null)
    try {
      await submit.mutateAsync()
      toast.success(t('review.submitted'))
      void navigate(`/applications/${draft.id}/submitted`)
    } catch (e) {
      setSubmitError(apiError(e))
    }
  }

  const props = { draft, value, info, saving: save.isPending, onChange }
  const body =
    step === 'owner' ? (
      <OwnerStep {...props} />
    ) : step === 'vehicle' ? (
      <VehicleStep {...props} />
    ) : step === 'zone_garage' ? (
      <ZoneGarageStep {...props} />
    ) : step === 'drivers' ? (
      <DriversStep {...props} />
    ) : step === 'documents' ? (
      <DocumentsStep {...props} />
    ) : (
      <ReviewStep
        {...props}
        onGo={go}
        onSubmit={() => void finish()}
        submitting={submit.isPending}
        submitError={submitError}
      />
    )

  return (
    <div className="grid max-w-5xl gap-4">
      <PageHeader
        title={t('wizard.title', { no: draft.application_no })}
        subtitle={t(`type.${draft.type}`)}
      />
      <nav aria-label={t('wizard.title', { no: draft.application_no })}>
        <ol className="m-0 flex list-none flex-wrap gap-2 p-0">
          {STEP_ORDER.map((s, i) => {
            const state = draft.steps[s]
            const current = s === step
            const ok = reachable(i)
            return (
              <li key={s}>
                <button
                  type="button"
                  disabled={!ok}
                  aria-current={current ? 'step' : undefined}
                  onClick={() => go(s)}
                  className={`min-h-11 rounded-full border px-3 text-sm ${current ? 'border-brand bg-brand text-white' : 'border-line bg-surface'} disabled:opacity-50`}
                >
                  <span aria-hidden>{digits(i + 1)}. </span>
                  {t(`wizard.steps.${s}`)}
                  <span className="sr-only">
                    {' '}
                    — {state?.valid ? t('wizard.stepValid') : t('wizard.stepOpen')}
                  </span>
                  {state?.valid ? (
                    <span aria-hidden> ✓</span>
                  ) : state?.saved ? (
                    <span aria-hidden> !</span>
                  ) : null}
                </button>
              </li>
            )
          })}
        </ol>
      </nav>

      <section aria-label={t(`wizard.steps.${step}`)} className="grid gap-3">
        <h2 className="m-0 text-lg font-semibold">{t(`wizard.steps.${step}`)}</h2>
        {body}
      </section>

      {/* the right edge stays free for the assistant's round button on a narrow screen */}
      <div className="flex flex-wrap items-center gap-2 max-sm:pe-16">
        {index > 0 ? (
          <Button variant="outline" onClick={() => go(STEP_ORDER[index - 1] as StepName)}>
            {t('wizard.back')}
          </Button>
        ) : null}
        {step !== 'declaration' ? (
          <Button onClick={() => void next()} disabled={save.isPending}>
            {save.isPending ? t('wizard.saving') : t('wizard.next')}
          </Button>
        ) : null}
        <Button
          variant="ghost"
          onClick={() => void persist(step, value)}
          disabled={save.isPending || !dirty}
        >
          {t('wizard.save')}
        </Button>
        <Button variant="ghost" asChild>
          <Link to="/applications">{t('detail.back')}</Link>
        </Button>
        {savedAt && !dirty ? (
          <span role="status" className="text-xs text-muted">
            {t('wizard.saved')}
          </span>
        ) : null}
      </div>
    </div>
  )
}

/** `/applications/drafts/:id/:step`: the counter wizard, resumable from "My drafts". */
export default function WizardPage() {
  const { t } = useTranslation('applications')
  const apiError = useApiError()
  const navigate = useNavigate()
  const { id, step } = useParams()
  const q = useDraft(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError && isApiError(q.error) && q.error.status === 404) {
    // no longer a draft (submitted or withdrawn): show the read-only application instead
    void navigate(`/applications/${id}`, { replace: true })
    return <LoadingState />
  }
  if (q.isError || !q.data)
    return (
      <ErrorState
        message={q.isError ? apiError(q.error) : t('wizard.notFound')}
        onRetry={() => void q.refetch()}
      />
    )
  if (q.data.state !== 'FORM_BOUGHT') {
    return (
      <ErrorState
        message={q.data.state === 'DRAFT' ? t('wizard.notBought') : t('wizard.locked')}
        onRetry={() => void navigate(`/applications/${q.data.id}`)}
      />
    )
  }
  if (!isStep(step)) {
    // open at the first step that is not complete yet (resume)
    const first = STEP_ORDER.find((s) => !q.data.steps[s]?.valid) ?? 'declaration'
    void navigate(`/applications/drafts/${q.data.id}/${first}`, { replace: true })
    return <LoadingState />
  }
  return <Wizard key={`${q.data.id}`} draft={q.data} step={step} />
}

import { FeeBreakdown } from '@/features/finance/components/FeeBreakdown'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { DocumentsStep } from '@/features/applications/components/steps/DocumentsStep'
import { VehicleStep } from '@/features/applications/components/steps/VehicleStep'
import { ZoneGarageStep } from '@/features/applications/components/steps/ZoneGarageStep'
import { WizardModeProvider } from '@/features/applications/components/WizardMode'
import type { FormData, StepName } from '@/features/applications/types'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  useCitizenApplication,
  useCitizenSaveStep,
  useConfirmApplication,
  usePayFormFee,
} from '../api/citizenApi'
import { CitizenDriversStep } from '../components/CitizenDriversStep'
import { CitizenReview } from '../components/CitizenReview'
import { CITIZEN_STEPS, type CitizenApplication, type CitizenStep } from '../types'

const isStep = (s: string | undefined): s is CitizenStep => CITIZEN_STEPS.includes(s as CitizenStep)

function Payment({ app }: { app: CitizenApplication }) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const pay = usePayFormFee(app.id)
  const [error, setError] = useState<string | null>(null)
  return (
    <div className="grid gap-4" aria-label={t('pay.title')}>
      <h2 className="m-0 text-lg font-semibold">{t('pay.title')}</h2>
      <p className="m-0">{t('pay.help')}</p>
      <p className="m-0 text-3xl font-semibold" aria-label={t('pay.amount')}>
        {app.form_fee?.amount ? formatMoney(app.form_fee.amount, lang) : '—'}
      </p>
      {app.form_fee?.breakdown ? <FeeBreakdown summary={app.form_fee.breakdown} /> : null}
      <p className="m-0 rounded-xl border border-warn bg-warn/10 p-3 text-sm">{t('pay.mock')}</p>
      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      <Button
        className="min-h-12 w-full"
        disabled={pay.isPending}
        onClick={() =>
          pay
            .mutateAsync(undefined)
            .then(() => {
              toast.success(t('pay.done'))
              void navigate(`/applications/${app.id}`)
            })
            .catch((e: unknown) => setError(apiError(e)))
        }
      >
        {pay.isPending ? t('pay.paying') : t('pay.button')}
      </Button>
      <Button asChild variant="ghost" className="min-h-11">
        <Link to={`/applications/${app.id}`}>{t('wizard.later')}</Link>
      </Button>
    </div>
  )
}

function Wizard({ app, step }: { app: CitizenApplication; step: CitizenStep }) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const save = useCitizenSaveStep(app.id)
  const confirm = useConfirmApplication(app.id)
  const [local, setLocal] = useState<Partial<Record<StepName, FormData>>>({})
  const [confirmError, setConfirmError] = useState<string | null>(null)
  const index = CITIZEN_STEPS.indexOf(step)
  const info = app.steps[step as StepName]
  const value = local[step as StepName] ?? ((app.form_data[step] as FormData | undefined) || {})
  const dirty = step in local
  const num = (n: number) => formatNumber(n, lang)

  const persist = async (target: StepName, data: FormData): Promise<boolean> => {
    try {
      const res = await save.mutateAsync({ step: target, data })
      setLocal((l) => Object.fromEntries(Object.entries(l).filter(([k]) => k !== target)))
      return res.valid
    } catch (e) {
      toast.error(apiError(e))
      return false
    }
  }
  const onChange = (data: FormData, opts?: { save?: boolean }) => {
    setLocal((l) => ({ ...l, [step]: data }))
    if (opts?.save) void persist(step as StepName, data)
  }
  const go = (target: StepName) => void navigate(`/apply/${app.id}/${target}`)
  const reachable = (i: number) =>
    i <= index || CITIZEN_STEPS.slice(0, i).every((s) => app.steps[s as StepName]?.valid)
  const next = async () => {
    const ok = await persist(step as StepName, value)
    const target = CITIZEN_STEPS[index + 1]
    if (ok && target) go(target)
  }
  const fee = app.form_fee?.amount ?? null

  const props = { draft: app as never, value, info, saving: save.isPending, onChange }
  const body =
    step === 'vehicle' ? (
      <VehicleStep {...props} />
    ) : step === 'zone_garage' ? (
      <ZoneGarageStep {...props} />
    ) : step === 'drivers' ? (
      <CitizenDriversStep {...props} />
    ) : step === 'documents' ? (
      <DocumentsStep {...props} />
    ) : (
      <CitizenReview
        {...props}
        fee={fee}
        onGo={go}
        confirming={confirm.isPending}
        confirmError={confirmError}
        onConfirm={() => {
          setConfirmError(null)
          confirm
            .mutateAsync(undefined)
            .then((res) => {
              const submitted = res.state !== 'DRAFT'
              if (submitted) toast.success(t('review.submitted'))
              void navigate(submitted ? `/applications/${res.id}` : `/apply/${res.id}/pay`)
            })
            .catch((e: unknown) => setConfirmError(apiError(e)))
        }}
      />
    )

  return (
    <WizardModeProvider value="citizen">
      <div className="grid gap-4 pb-24">
        <div>
          <p className="m-0 text-xs text-muted">{app.application_no}</p>
          <h2 className="m-0 text-xl font-semibold">{t(`wizard.steps.${step}`)}</h2>
          <ol
            className="m-0 mt-2 flex list-none gap-1.5 p-0"
            aria-label={t('wizard.progress', {
              n: num(index + 1),
              total: num(CITIZEN_STEPS.length),
            })}
          >
            {CITIZEN_STEPS.map((s, i) => (
              <li key={s} className="flex-1">
                <button
                  type="button"
                  disabled={!reachable(i)}
                  aria-current={s === step ? 'step' : undefined}
                  aria-label={`${num(i + 1)}. ${t(`wizard.steps.${s}`)}`}
                  onClick={() => go(s as StepName)}
                  className={`h-3 w-full rounded-full ${s === step ? 'bg-brand' : app.steps[s as StepName]?.valid ? 'bg-good' : 'bg-line'} disabled:opacity-60`}
                />
              </li>
            ))}
          </ol>
        </div>
        <section aria-label={t(`wizard.steps.${step}`)} className="grid gap-3">
          {body}
        </section>
        {step !== 'declaration' ? (
          <div className="fixed inset-x-0 bottom-0 z-10 flex gap-2 border-t border-line bg-surface p-3">
            {index > 0 ? (
              <Button
                variant="outline"
                className="min-h-12 flex-1"
                onClick={() => go(CITIZEN_STEPS[index - 1] as StepName)}
              >
                {t('wizard.back')}
              </Button>
            ) : (
              <Button asChild variant="outline" className="min-h-12 flex-1">
                <Link to="/home">{t('wizard.exit')}</Link>
              </Button>
            )}
            <Button
              className="min-h-12 flex-[2]"
              onClick={() => void next()}
              disabled={save.isPending}
            >
              {save.isPending ? t('wizard.saving') : t('wizard.next')}
            </Button>
          </div>
        ) : null}
        {dirty && step !== 'declaration' ? (
          <p role="status" className="m-0 text-xs text-muted">
            {t('wizard.unsaved')}
          </p>
        ) : null}
      </div>
    </WizardModeProvider>
  )
}

/** `/apply/:id/:step` (and `/apply/:id/pay` once a form fee is due). */
export default function ApplyWizardPage() {
  const { t } = useTranslation('citizen')
  const apiError = useApiError()
  const navigate = useNavigate()
  const { id, step } = useParams()
  const q = useCitizenApplication(id)
  const state = q.data?.state
  // W5.1: a confirmed online draft waits for its form fee (it has the fee's invoice)
  const awaitingFee = state === 'DRAFT' && q.data?.form_fee != null
  const missing = q.isError && isApiError(q.error) && q.error.status === 404

  useEffect(() => {
    if (!q.data) return
    if (awaitingFee && step !== 'pay') void navigate(`/apply/${q.data.id}/pay`, { replace: true })
    else if (state && state !== 'DRAFT')
      void navigate(`/applications/${q.data.id}`, { replace: true })
    else if (state === 'DRAFT' && !isStep(step)) {
      const first = CITIZEN_STEPS.find((s) => !q.data.steps[s as StepName]?.valid) ?? 'declaration'
      void navigate(`/apply/${q.data.id}/${first}`, { replace: true })
    }
  }, [q.data, state, step, navigate, awaitingFee])

  if (q.isLoading) return <LoadingState />
  if (missing)
    return <ErrorState message={t('wizard.notFound')} onRetry={() => void navigate('/home')} />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  if (awaitingFee) return <Payment app={q.data} />
  if (state === 'DRAFT' && isStep(step)) return <Wizard key={q.data.id} app={q.data} step={step} />
  return <LoadingState />
}

import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { pickLang, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  usePolicies,
  usePolicyOptions,
  useSavePolicy,
  useSetPolicyActive,
  useValidatePolicy,
} from '../api/approvalApi'
import { needsNoRole } from '../policyRules'
import type { Policy, PolicyIssue, PolicyStep, StepMode } from '../types'

const TYPES = [
  'NEW',
  'REGULARISE',
  'TRANSFER',
  'DUPLICATE_PLATE',
  'DUPLICATE_BLUE_BOOK',
  'CANCEL',
  // W6.3 and W8.1: the yearly fitness and the changes after registration
  'FITNESS_RENEWAL',
  'OWNER_CHANGE',
  'VEHICLE_CHANGE',
  'DRIVER_CHANGE',
  // X6.3: the driver card is retired for new work (ADR-X54); its policy is closed, not deleted
  // X3.2: licence applications
  'MANUFACTURER_LICENCE',
  'MODEL_APPROVAL',
  'DRIVING_LICENCE',
  'GARAGE_LICENCE',
  'LICENCE_RENEWAL',
]
const MODES: StepMode[] = ['ANY_ONE', 'ALL', 'MIN_N']

const blankStep = (no: number): PolicyStep => ({
  step_no: no,
  name_bn: '',
  name_en: '',
  role: '',
  mode: 'ANY_ONE',
  min_approvals: 1,
  sla_working_days: 5,
  gates: [],
  allow_reject: false,
})

interface Draft {
  id?: string
  application_type: string
  name_bn: string
  name_en: string
  is_active: boolean
  steps: PolicyStep[]
}

const fromPolicy = (p: Policy): Draft => ({
  id: p.id,
  application_type: p.application_type,
  name_bn: p.name_bn,
  name_en: p.name_en,
  is_active: p.is_active,
  steps: p.steps.map((s) => ({ ...s, role: s.role_code ?? s.role })),
})

/** Settings → Approval policies: the chain of steps per application type. Parallel steps share a
 * step number. Problems are shown as you edit; saving is refused while any remain. */
function Editor({
  draft,
  onChange,
  onClose,
}: {
  draft: Draft
  onChange: (d: Draft) => void
  onClose: () => void
}) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  const apiError = useApiError()
  const options = usePolicyOptions()
  const validate = useValidatePolicy()
  const save = useSavePolicy()
  const [issues, setIssues] = useState<PolicyIssue[]>([])
  const { mutate: check } = validate

  useEffect(() => {
    const id = window.setTimeout(() => {
      check(draft.steps, { onSuccess: (r) => setIssues(r.issues) })
    }, 300)
    return () => window.clearTimeout(id)
  }, [draft.steps, check])

  const setStep = (i: number, patch: Partial<PolicyStep>) =>
    onChange({ ...draft, steps: draft.steps.map((s, k) => (k === i ? { ...s, ...patch } : s)) })
  const move = (i: number, d: -1 | 1) => {
    const steps = [...draft.steps]
    const j = i + d
    if (j < 0 || j >= steps.length) return
    const a = steps[i] as PolicyStep
    const b = steps[j] as PolicyStep
    steps[i] = { ...b, step_no: a.step_no }
    steps[j] = { ...a, step_no: b.step_no }
    onChange({ ...draft, steps })
  }
  const complete =
    draft.name_bn.trim() !== '' &&
    draft.name_en.trim() !== '' &&
    draft.steps.every(
      (s) =>
        s.name_bn.trim() !== '' &&
        s.name_en.trim() !== '' &&
        // a payment, booking or system stage, or a step of the applicant, has no role
        (s.role !== '' || needsNoRole(s)),
    )

  const submit = () =>
    save
      .mutateAsync({
        ...(draft.id ? { id: draft.id } : {}),
        body: {
          application_type: draft.application_type,
          op_zone: null,
          name_bn: draft.name_bn,
          name_en: draft.name_en,
          is_active: draft.is_active,
          steps: draft.steps,
        },
      })
      .then(() => {
        toast.success(t('policy.saved'))
        onClose()
      })
      .catch((e: unknown) => toast.error(apiError(e)))

  return (
    <form
      aria-label={t('policy.editor')}
      className="grid gap-4 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (complete && issues.length === 0) void submit()
      }}
    >
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label={t('policy.type')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={draft.application_type}
              disabled={Boolean(draft.id)}
              onChange={(e) => onChange({ ...draft, application_type: e.target.value })}
            >
              {TYPES.map((k) => (
                <option key={k} value={k}>
                  {t(`policy.types.${k}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('policy.nameBn')}
          value={draft.name_bn}
          onChange={(e) => onChange({ ...draft, name_bn: e.target.value })}
        />
        <TextField
          label={t('policy.nameEn')}
          value={draft.name_en}
          onChange={(e) => onChange({ ...draft, name_en: e.target.value })}
        />
      </div>

      <ol className="m-0 grid list-none gap-3 p-0" aria-label={t('policy.steps')}>
        {draft.steps.map((s, i) => (
          <li key={i} className="grid gap-3 rounded-lg border border-line p-3">
            <div className="flex flex-wrap items-center gap-2">
              <strong>{t('policy.stepN', { n: i + 1 })}</strong>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="min-h-11"
                aria-label={t('policy.up')}
                onClick={() => move(i, -1)}
              >
                ↑
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="min-h-11"
                aria-label={t('policy.down')}
                onClick={() => move(i, 1)}
              >
                ↓
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="ms-auto min-h-11"
                onClick={() => onChange({ ...draft, steps: draft.steps.filter((_, k) => k !== i) })}
              >
                {t('policy.removeStep')}
              </Button>
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <TextField
                label={t('policy.stepNo')}
                type="number"
                min={1}
                value={s.step_no}
                onChange={(e) => setStep(i, { step_no: Number(e.target.value) })}
              />
              <TextField
                label={t('policy.nameBn')}
                value={s.name_bn}
                onChange={(e) => setStep(i, { name_bn: e.target.value })}
              />
              <TextField
                label={t('policy.nameEn')}
                value={s.name_en}
                onChange={(e) => setStep(i, { name_en: e.target.value })}
              />
              <Field label={t('policy.role')}>
                {(id) => (
                  <select
                    id={id}
                    className={selectClass}
                    value={s.role}
                    onChange={(e) => setStep(i, { role: e.target.value })}
                  >
                    <option value="">{t('panel.choose')}</option>
                    {(options.data?.roles ?? []).map((r) => (
                      <option key={r.code} value={r.code}>
                        {pickLang(r as unknown as Record<string, unknown>, 'name', lang)}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
              <Field label={t('policy.mode')}>
                {(id) => (
                  <select
                    id={id}
                    className={selectClass}
                    value={s.mode}
                    onChange={(e) => setStep(i, { mode: e.target.value as StepMode })}
                  >
                    {MODES.map((m) => (
                      <option key={m} value={m}>
                        {t(`progress.mode.${m}`)}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
              {s.mode === 'MIN_N' ? (
                <TextField
                  label={t('policy.minN')}
                  type="number"
                  min={1}
                  value={s.min_approvals}
                  onChange={(e) => setStep(i, { min_approvals: Number(e.target.value) })}
                />
              ) : null}
              <TextField
                label={t('policy.sla')}
                type="number"
                min={1}
                value={s.sla_working_days}
                onChange={(e) => setStep(i, { sla_working_days: Number(e.target.value) })}
              />
            </div>
            <fieldset className="m-0 flex flex-wrap gap-3 border-0 p-0">
              <legend className="mb-1 text-sm font-semibold">{t('policy.gates')}</legend>
              {(options.data?.gates ?? []).map((g) => (
                <label key={g} className="flex min-h-11 items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={s.gates.includes(g)}
                    onChange={(e) =>
                      setStep(i, {
                        gates: e.target.checked ? [...s.gates, g] : s.gates.filter((x) => x !== g),
                      })
                    }
                  />
                  {t(`policy.gate.${g}`, g)}
                </label>
              ))}
              <label className="flex min-h-11 items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={s.allow_reject}
                  onChange={(e) => setStep(i, { allow_reject: e.target.checked })}
                />
                {t('policy.allowReject')}
              </label>
            </fieldset>
            {issues
              .filter((x) => x.step === i)
              .map((x, k) => (
                <p key={k} role="alert" className="m-0 text-sm text-bad">
                  {lang === 'bn' ? x.message_bn : x.message_en}
                </p>
              ))}
          </li>
        ))}
      </ol>
      {issues
        .filter((x) => x.step === null)
        .map((x, k) => (
          <p key={k} role="alert" className="m-0 text-sm text-bad">
            {lang === 'bn' ? x.message_bn : x.message_en}
          </p>
        ))}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="outline"
          className="min-h-11"
          onClick={() =>
            onChange({
              ...draft,
              steps: [
                ...draft.steps,
                blankStep(Math.max(0, ...draft.steps.map((s) => s.step_no)) + 1),
              ],
            })
          }
        >
          {t('policy.addStep')}
        </Button>
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={draft.is_active}
            onChange={(e) => onChange({ ...draft, is_active: e.target.checked })}
          />
          {t('policy.active')}
        </label>
        <Button
          type="submit"
          className="ms-auto min-h-11"
          disabled={!complete || issues.length > 0 || save.isPending}
        >
          {t('policy.save')}
        </Button>
        <Button type="button" variant="ghost" className="min-h-11" onClick={onClose}>
          {t('panel.cancel')}
        </Button>
      </div>
      <p className="m-0 text-xs text-muted">{t('policy.snapshotNote')}</p>
    </form>
  )
}

export default function PolicyEditorPage() {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  const apiError = useApiError()
  const policies = usePolicies()
  const toggle = useSetPolicyActive()
  const [draft, setDraft] = useState<Draft | null>(null)

  if (policies.isLoading) return <LoadingState />
  if (policies.isError || !policies.data)
    return <ErrorState message={apiError(policies.error)} onRetry={() => void policies.refetch()} />
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('policy.title')}
        subtitle={t('policy.subtitle')}
        actions={
          <Can perm="settings.policies_manage">
            <Button
              className="min-h-11"
              onClick={() =>
                setDraft({
                  application_type: 'NEW',
                  name_bn: '',
                  name_en: '',
                  is_active: true,
                  steps: [blankStep(1)],
                })
              }
            >
              {t('policy.new')}
            </Button>
          </Can>
        }
      />
      {draft ? <Editor draft={draft} onChange={setDraft} onClose={() => setDraft(null)} /> : null}
      <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('policy.title')}>
        {policies.data.map((p) => (
          <li key={p.id} className="grid gap-1 rounded-xl border border-line bg-surface p-3">
            <div className="flex flex-wrap items-center gap-2">
              <strong>{t(`policy.types.${p.application_type}`)}</strong>
              <span className="text-sm">
                {pickLang(p as unknown as Record<string, unknown>, 'name', lang)} · v
                {formatNumber(p.version, lang)}
              </span>
              <StatusChip variant={p.is_active ? 'good' : 'neutral'}>
                {p.is_active ? t('policy.activeChip') : t('policy.inactiveChip')}
              </StatusChip>
              <Can perm="settings.policies_manage">
                <span className="ms-auto flex gap-1">
                  <Button
                    variant="outline"
                    size="sm"
                    className="min-h-11"
                    onClick={() => setDraft(fromPolicy(p))}
                  >
                    {t('policy.edit')}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="min-h-11"
                    disabled={toggle.isPending}
                    onClick={() =>
                      void toggle
                        .mutateAsync({ id: p.id, active: !p.is_active })
                        .catch((e: unknown) => toast.error(apiError(e)))
                    }
                  >
                    {p.is_active ? t('policy.deactivate') : t('policy.activate')}
                  </Button>
                </span>
              </Can>
            </div>
            <p className="m-0 text-sm text-muted">
              {p.steps
                .map(
                  (s) =>
                    `${formatNumber(s.step_no, lang)}. ${pickLang(s as unknown as Record<string, unknown>, 'role_name', lang)}`,
                )
                .join(' → ')}
            </p>
          </li>
        ))}
      </ul>
    </div>
  )
}

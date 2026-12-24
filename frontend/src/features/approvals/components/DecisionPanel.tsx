import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useUiStyle } from '@/shared/style/context'
import { toast } from 'sonner'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useEscalationTargets, useReassignTargets, useTaskAction } from '../api/approvalApi'
import type { ApprovalTaskDetail } from '../types'

type Mode = null | 'approve' | 'reject' | 'return' | 'clarify' | 'escalate' | 'reassign'

function Area({
  id,
  label,
  value,
  onChange,
  hint,
}: {
  id: string
  label: string
  value: string
  onChange: (v: string) => void
  hint?: string
}) {
  return (
    <Field label={label} {...(hint ? { hint } : {})}>
      {(fid) => (
        <textarea
          id={`${id}-${fid}`}
          rows={3}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="w-full rounded-md border border-line bg-surface p-2 text-ink"
          aria-label={label}
        />
      )}
    </Field>
  )
}

/**
 * Claim and the six decisions. Gate failures are shown before the click (approve stays off while one
 * holds); a rejection needs both reasons (20+ characters each) and is only offered where allowed.
 */
export function DecisionPanel({ task }: { task: ApprovalTaskDetail }) {
  const { t } = useTranslation('approvals')
  const { style } = useUiStyle()
  const lang = useLang()
  const apiError = useApiError()
  const act = useTaskAction(task.id)
  const [mode, setMode] = useState<Mode>(null)
  const [comment, setComment] = useState('')
  const [reasonBn, setReasonBn] = useState('')
  const [reasonEn, setReasonEn] = useState('')
  const [text, setText] = useState('')
  const [target, setTarget] = useState('')
  const [limitAck, setLimitAck] = useState(false)
  const [addToMaster, setAddToMaster] = useState<boolean | null>(null)
  const [maker, setMaker] = useState('')
  const [noReason, setNoReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const targets = useEscalationTargets(task.id, mode === 'escalate')
  const reassignees = useReassignTargets(task.id, mode === 'reassign')
  const n = (v: number) => formatNumber(v, lang)
  const open = task.status === 'PENDING'
  const mine = task.claimed_by_me
  const gateOpen = task.gate_failures.length > 0
  const nidLimit = task.limits?.nid ?? null
  const ackRequired = Boolean(nidLimit?.ack_required)
  const chassis = task.chassis_review?.needs_decision ? task.chassis_review : null
  const reasonMin = task.reject_min_chars
  const canReject = task.step.is_final || task.step.allow_reject
  const bnLen = reasonBn.trim().length
  const enLen = reasonEn.trim().length

  const run = (action: Parameters<typeof act.mutateAsync>[0]['action'], body?: unknown) => {
    setError(null)
    act
      .mutateAsync({ action, body })
      .then(() => {
        toast.success(t(`done.${action}`))
        setMode(null)
        setComment('')
        setReasonBn('')
        setReasonEn('')
        setText('')
        setTarget('')
        setLimitAck(false)
        setAddToMaster(null)
        setMaker('')
        setNoReason('')
      })
      .catch((e: unknown) => setError(apiError(e)))
  }

  if (!open) return <p className="m-0 text-sm text-muted">{t('panel.closed')}</p>
  if (!task.can_act) return <p className="m-0 text-sm text-muted">{t('panel.notYours')}</p>

  const submit = () => {
    if (mode === 'approve')
      run('approve', {
        comment,
        limit_acknowledged: limitAck,
        ...(chassis
          ? {
              chassis_decision: addToMaster
                ? { add_to_master: true, manufacturer: maker }
                : { add_to_master: false, reason: noReason.trim() },
            }
          : {}),
      })
    else if (mode === 'reject')
      run('reject', { reason_bn: reasonBn.trim(), reason_en: reasonEn.trim() })
    else if (mode === 'return') run('return', { reason: text })
    else if (mode === 'clarify') run('clarify', { question: text })
    else if (mode === 'escalate') run('escalate', { to_user_id: target, reason: text })
    else if (mode === 'reassign') run('reassign', { to_user_id: target })
  }
  const ready =
    mode === 'approve'
      ? !gateOpen &&
        (!ackRequired || (limitAck && comment.trim().length > 0)) &&
        (!chassis ||
          (addToMaster === true && Boolean(maker)) ||
          (addToMaster === false && noReason.trim().length > 0))
      : mode === 'reject'
        ? canReject && bnLen >= reasonMin && enLen >= reasonMin
        : mode === 'return' || mode === 'clarify'
          ? text.trim().length > 0
          : mode === 'escalate'
            ? Boolean(target) && text.trim().length > 0
            : mode === 'reassign'
              ? Boolean(target)
              : false

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap gap-2">
        {mine ? (
          <Button variant="outline" disabled={act.isPending} onClick={() => run('release')}>
            {t('panel.release')}
          </Button>
        ) : (
          <Button variant="outline" disabled={act.isPending} onClick={() => run('claim')}>
            {t('panel.claim')}
          </Button>
        )}
        {task.claimed_by && !mine ? (
          <span className="self-center text-xs text-muted">
            {t('panel.claimedBy', {
              name: pickLang(task.claimed_by as unknown as Record<string, unknown>, 'name', lang),
            })}
          </span>
        ) : null}
      </div>

      {gateOpen ? (
        <div role="alert" className="rounded-xl border border-warn bg-warn/10 p-3 text-sm">
          <p className="m-0 font-semibold">{t('panel.gates')}</p>
          <ul className="m-0 mt-1 list-disc ps-5">
            {task.gate_failures.map((g) => (
              <li key={g.gate}>{lang === 'bn' ? g.message_bn : g.message_en}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {task.open_clarification ? (
        <p role="status" className="m-0 rounded-xl border border-line bg-soft p-3 text-sm">
          {t('panel.waitingAnswer', { question: task.open_clarification.question })}
        </p>
      ) : null}

      <div role="group" aria-label={t('panel.title')} className="flex flex-wrap gap-2">
        <Button data-action="approve" disabled={act.isPending} onClick={() => setMode('approve')}>
          {/* nothi calls the approving move "sign and send" (X12.4) and poth "approve and send"
              (X12.5); it is the same action */}
          {style === 'nothi'
            ? t('panel.signSend')
            : style === 'poth'
              ? t('panel.approveSend')
              : t('panel.approve')}
        </Button>
        <Button data-action="reject" variant="outline" onClick={() => setMode('reject')}>
          {t('panel.reject')}
        </Button>
        <Button data-action="return" variant="outline" onClick={() => setMode('return')}>
          {t('panel.return')}
        </Button>
        <Button variant="outline" onClick={() => setMode('clarify')}>
          {t('panel.clarify')}
        </Button>
        {task.can_escalate ? (
          <Button variant="outline" onClick={() => setMode('escalate')}>
            {t('panel.escalate')}
          </Button>
        ) : null}
        {task.can_reassign ? (
          <Button variant="outline" onClick={() => setMode('reassign')}>
            {t('panel.reassign')}
          </Button>
        ) : null}
      </div>

      {mode ? (
        <form
          aria-label={t(`panel.${mode}`)}
          className="grid gap-3 rounded-xl border border-line bg-surface p-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (ready) submit()
          }}
        >
          <h4 className="m-0 text-sm font-semibold">{t(`panel.${mode}`)}</h4>
          {mode === 'approve' && chassis ? (
            <fieldset className="grid gap-2 rounded-lg border border-bad p-2 text-sm">
              <legend className="px-1 font-semibold">{t('chassis.question')}</legend>
              <p className="m-0" dir="ltr">
                {chassis.chassis_no} · {chassis.motor_no}
              </p>
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  name="add-to-master"
                  checked={addToMaster === true}
                  onChange={() => setAddToMaster(true)}
                />
                {t('chassis.yes')}
              </label>
              {addToMaster === true ? (
                <Field label={t('chassis.manufacturer')}>
                  {(id) => (
                    <select
                      id={id}
                      className={selectClass}
                      value={maker}
                      onChange={(e) => setMaker(e.target.value)}
                    >
                      <option value="">{t('panel.choose')}</option>
                      {chassis.manufacturers.map((m) => (
                        <option key={m.id} value={m.id}>
                          {pickLang(m as unknown as Record<string, unknown>, 'name', lang)}
                        </option>
                      ))}
                    </select>
                  )}
                </Field>
              ) : null}
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  name="add-to-master"
                  checked={addToMaster === false}
                  onChange={() => setAddToMaster(false)}
                />
                {t('chassis.no')}
              </label>
              {addToMaster === false ? (
                <Area id="nr" label={t('chassis.reason')} value={noReason} onChange={setNoReason} />
              ) : null}
            </fieldset>
          ) : null}
          {mode === 'approve' && nidLimit?.exceeds ? (
            <div role="status" className="rounded-lg border border-warn bg-warn/10 p-2 text-sm">
              <p className="m-0 font-semibold">
                {t('limit.title', { count: n(nidLimit.count), limit: n(nidLimit.limit) })}
              </p>
              <ul className="m-0 mt-1 list-disc ps-5">
                {(['registered', 'approved', 'open', 'declared', 'other_cc'] as const).map((k) => (
                  <li key={k}>
                    {t(`limit.${k}`)}: {n(nidLimit.breakdown[k])}
                  </li>
                ))}
              </ul>
              {Object.keys(nidLimit.cities ?? {}).length > 0 ? (
                <>
                  <p className="m-0 mt-2 font-semibold">{t('limit.cities')}</p>
                  <ul className="m-0 mt-1 list-disc ps-5">
                    {Object.entries(nidLimit.cities).map(([city, count]) => (
                      <li key={city}>{t('limit.city', { name: city, count: n(count) })}</li>
                    ))}
                  </ul>
                </>
              ) : null}
            </div>
          ) : null}
          {mode === 'approve' && nidLimit?.hub_warning ? (
            <p role="status" className="m-0 rounded-lg border border-warn bg-warn/10 p-2 text-sm">
              {t('limit.hubDown')}
            </p>
          ) : null}
          {mode === 'approve' ? (
            <Area id="c" label={t('panel.comment')} value={comment} onChange={setComment} />
          ) : null}
          {mode === 'approve' && ackRequired ? (
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={limitAck}
                onChange={(e) => setLimitAck(e.target.checked)}
              />
              {t('limit.ack')}
            </label>
          ) : null}
          {mode === 'reject' ? (
            <>
              {!canReject ? (
                <p role="alert" className="m-0 text-sm text-bad">
                  {t('panel.rejectFinalOnly')}
                </p>
              ) : null}
              <Area
                id="bn"
                label={t('panel.reasonBn')}
                value={reasonBn}
                onChange={setReasonBn}
                hint={t('panel.minChars', { n: n(reasonMin), count: n(bnLen) })}
              />
              <Area
                id="en"
                label={t('panel.reasonEn')}
                value={reasonEn}
                onChange={setReasonEn}
                hint={t('panel.minChars', { n: n(reasonMin), count: n(enLen) })}
              />
            </>
          ) : null}
          {mode === 'return' ? (
            <Area id="r" label={t('panel.returnReason')} value={text} onChange={setText} />
          ) : null}
          {mode === 'clarify' ? (
            <Area id="q" label={t('panel.question')} value={text} onChange={setText} />
          ) : null}
          {mode === 'escalate' ? (
            <>
              <Field label={t('panel.escalateTo')}>
                {(id) => (
                  <select
                    id={id}
                    className={selectClass}
                    value={target}
                    onChange={(e) => setTarget(e.target.value)}
                  >
                    <option value="">{t('panel.choose')}</option>
                    {(targets.data ?? []).map((x) => (
                      <option key={x.user_id} value={x.user_id}>
                        {pickLang(x as unknown as Record<string, unknown>, 'name', lang)} ·{' '}
                        {pickLang(x as unknown as Record<string, unknown>, 'role_name', lang)} ·{' '}
                        {t('panel.rank', { n: n(x.rank) })}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
              {targets.isSuccess && targets.data.length === 0 ? (
                <p className="m-0 text-sm text-muted">{t('panel.noTargets')}</p>
              ) : null}
              <Area id="e" label={t('panel.escalateReason')} value={text} onChange={setText} />
            </>
          ) : null}
          {mode === 'reassign' ? (
            <Field label={t('panel.reassignTo')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={target}
                  onChange={(e) => setTarget(e.target.value)}
                >
                  <option value="">{t('panel.choose')}</option>
                  {(reassignees.data ?? []).map((x) => (
                    <option key={x.user_id} value={x.user_id}>
                      {pickLang(x as unknown as Record<string, unknown>, 'name', lang)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          ) : null}
          {error ? (
            <p role="alert" className="m-0 text-sm text-bad">
              {error}
            </p>
          ) : null}
          <div className="flex gap-2">
            <Button type="submit" disabled={!ready || act.isPending}>
              {t('panel.confirm')}
            </Button>
            <Button type="button" variant="ghost" onClick={() => setMode(null)}>
              {t('panel.cancel')}
            </Button>
          </div>
        </form>
      ) : null}
    </div>
  )
}

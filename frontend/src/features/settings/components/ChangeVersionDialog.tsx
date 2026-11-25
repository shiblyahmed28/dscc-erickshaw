import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { todayDhaka } from '../lib/dates'
import type { ChangeInput, Plan } from '../types'

interface Props {
  open: boolean
  title: string
  description?: string
  /** First date offered (default today); a super administrator may go back further. */
  initialDate?: string
  /** Earliest date a normal administrator may choose (default today). */
  minDate?: string
  isSuperAdmin: boolean
  /** The value inputs (rule value or fee amount); parent owns that state. */
  children: ReactNode
  /** False while the value is empty or invalid. */
  valueValid: boolean
  /** Ask the server what the change would do (dry run). */
  preview: (input: ChangeInput) => Promise<Plan>
  /** Ask for the Gazette/notice reference (rules and fees); master settings have none. */
  withReference?: boolean
  /** Make the change. */
  submit: (input: ChangeInput) => Promise<unknown>
  successMessage: string
  onClose: () => void
}

const BLANK = { gazette_ref: '', reason: '' }

/**
 * Shared flow for every versioned change: effective date + reference + reason, then the server's
 * dry-run summary, then confirm. Nothing is saved before the confirmation.
 */
function ChangeVersionInner({
  open,
  title,
  description,
  initialDate,
  minDate,
  isSuperAdmin,
  children,
  valueValid,
  withReference = true,
  preview,
  submit,
  successMessage,
  onClose,
}: Props) {
  const { t } = useTranslation('settings')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const today = todayDhaka()
  const [date, setDate] = useState(initialDate ?? today)
  const [fields, setFields] = useState(BLANK)
  const [plan, setPlan] = useState<Plan | null>(null)
  const [errors, setErrors] = useState<string[]>([])
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const input = (): ChangeInput => ({
    effective_from: date,
    gazette_ref: fields.gazette_ref.trim(),
    reason: fields.reason.trim(),
  })

  const review = async () => {
    const problems: string[] = []
    if (!date) problems.push('date')
    if (!valueValid) problems.push('value')
    if (withReference && !fields.gazette_ref.trim()) problems.push('reference')
    if (!fields.reason.trim()) problems.push('reason')
    setErrors(problems)
    setMessage(null)
    if (problems.length) return
    setBusy(true)
    try {
      setPlan(await preview(input()))
    } catch (e) {
      setMessage(apiError(e))
    } finally {
      setBusy(false)
    }
  }

  const confirm = async () => {
    setBusy(true)
    setMessage(null)
    try {
      await submit(input())
      toast.success(successMessage)
      onClose()
    } catch (e) {
      setMessage(apiError(e))
      setPlan(null)
    } finally {
      setBusy(false)
    }
  }

  const err = (key: string) => (errors.includes(key) ? t(`change.errors.${key}`) : undefined)
  const showDate = (iso: string | null) => (iso ? formatDate(iso, lang) : t('change.openEnd'))

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription className={description ? undefined : 'sr-only'}>
            {description ?? title}
          </DialogDescription>
        </DialogHeader>

        {plan === null ? (
          <div className="grid gap-3">
            {children}
            {err('value') ? (
              <p role="alert" className="m-0 text-[12.5px] text-bad">
                {err('value')}
              </p>
            ) : null}
            <TextField
              label={t('change.effectiveFrom')}
              type="date"
              value={date}
              min={isSuperAdmin ? undefined : (minDate ?? today)}
              error={err('date')}
              hint={isSuperAdmin ? undefined : t('change.superNote')}
              onChange={(e) => setDate(e.target.value)}
            />
            {withReference ? (
              <TextField
                label={t('change.reference')}
                value={fields.gazette_ref}
                error={err('reference')}
                onChange={(e) => setFields({ ...fields, gazette_ref: e.target.value })}
              />
            ) : null}
            <div className="grid gap-1">
              <label htmlFor="change-reason" className="text-sm font-medium">
                {t('change.reason')}
              </label>
              <textarea
                id="change-reason"
                rows={3}
                value={fields.reason}
                onChange={(e) => setFields({ ...fields, reason: e.target.value })}
                className="w-full rounded-md border border-line bg-surface p-2 text-ink"
              />
              {err('reason') ? (
                <p role="alert" className="m-0 text-[12.5px] text-bad">
                  {err('reason')}
                </p>
              ) : null}
            </div>
          </div>
        ) : (
          <section aria-label={t('change.planTitle')} className="grid gap-2 text-sm">
            <h3 className="m-0 text-base font-semibold">{t('change.planTitle')}</h3>
            <ul className="m-0 grid list-disc gap-1 pl-5">
              {plan.kind !== 'delete' && plan.effective_from ? (
                <li>
                  {plan.kind === 'edit'
                    ? t('change.edits', { date: showDate(plan.effective_from) })
                    : plan.effective_to
                      ? t('change.opensUntil', {
                          date: showDate(plan.effective_from),
                          to: showDate(plan.effective_to),
                        })
                      : t('change.opens', { date: showDate(plan.effective_from) })}
                </li>
              ) : null}
              {plan.kind === 'delete' ? <li>{t('change.deletes')}</li> : null}
              {plan.adjusts.map((a) => (
                <li key={a.id}>
                  {plan.kind === 'delete'
                    ? a.new_effective_to
                      ? t('change.reopens', {
                          from: showDate(a.effective_from),
                          to: showDate(a.new_effective_to),
                        })
                      : t('change.reopensOpen', { from: showDate(a.effective_from) })
                    : t('change.closes', {
                        from: showDate(a.effective_from),
                        to: showDate(a.new_effective_to),
                      })}
                </li>
              ))}
              <li>
                {t('change.deadlines', {
                  count: plan.open_deadlines.length
                    ? formatNumber(plan.open_deadlines.length, lang)
                    : t('change.none'),
                })}
              </li>
            </ul>
            {plan.back_dated ? (
              <p role="alert" className="m-0 font-semibold text-bad">
                {t('change.backDated', { date: showDate(plan.effective_from) })}
              </p>
            ) : null}
          </section>
        )}

        {message ? (
          <p role="alert" className="m-0 text-bad">
            {message}
          </p>
        ) : null}

        <DialogFooter>
          {plan === null ? (
            <>
              <Button variant="ghost" onClick={onClose}>
                {tc('action.cancel')}
              </Button>
              <Button disabled={busy} onClick={() => void review()}>
                {t('change.review')}
              </Button>
            </>
          ) : (
            <>
              <Button variant="ghost" onClick={() => setPlan(null)}>
                {t('change.back')}
              </Button>
              <Button disabled={busy} onClick={() => void confirm()}>
                {t('change.confirm')}
              </Button>
            </>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/** Remounts when it opens, so every use starts with fresh fields. */
export function ChangeVersionDialog(props: Props) {
  return <ChangeVersionInner key={props.open ? 'open' : 'closed'} {...props} />
}

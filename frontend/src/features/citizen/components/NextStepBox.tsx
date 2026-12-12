import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { NextStep } from '../types'

/** X9.4: the next step of an application: what it is, who is waited for, the amount and the day
 * when there are any, and the button that does it. The words come from the server (one function
 * for the list, the tracker, the dashboard and the e-mails); nothing is decided here. */
export function NextStepBox({
  step,
  compact = false,
  tone,
}: {
  step: NextStep
  compact?: boolean
  /** `now`: poth's yellow "your task now" card; `ticket`: nothi's ruled ticket (X12.6). */
  tone?: 'now' | 'ticket'
}) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  const title = lang === 'bn' ? step.title_bn : step.title_en
  const text = lang === 'bn' ? step.text_bn : step.text_en
  const mine = step.blocking_party === 'CITIZEN'
  return (
    <div
      data-testid="next-step"
      data-code={step.code}
      data-slot={tone ? `next-${tone}` : undefined}
      data-mine={mine || undefined}
      className={
        tone
          ? 'grid gap-1 p-4'
          : `grid gap-1 rounded-lg border p-3 ${mine ? 'border-warn bg-warn/10' : 'border-line bg-soft'}`
      }
    >
      {compact ? null : (
        <p className="m-0 text-xs uppercase text-muted">
          {mine ? t('nextStep.you') : t(`nextStep.party.${step.blocking_party}`)}
        </p>
      )}
      <p className="m-0 font-semibold" data-testid="next-step-title">
        {title}
      </p>
      <p className="m-0 text-sm" data-testid="next-action">
        {text}
      </p>
      {step.amount ? (
        <p className="m-0 text-sm" data-testid="next-step-amount">
          {t('nextStep.amount', { amount: formatMoney(step.amount, lang) })}
        </p>
      ) : null}
      {step.due_at ? (
        <p className="m-0 text-sm" data-testid="next-step-due">
          {t(step.appointment ? 'nextStep.on' : 'nextStep.due', {
            date: formatDate(step.due_at, lang),
          })}
        </p>
      ) : null}
      {step.appointment ? (
        <p className="m-0 text-sm" data-testid="next-step-place">
          {lang === 'bn' ? step.appointment.place_bn : step.appointment.place_en}
        </p>
      ) : null}
      {step.button ? (
        <Button asChild className="min-h-11 justify-self-start">
          <Link to={step.button.target}>
            {lang === 'bn' ? step.button.label_bn : step.button.label_en}
          </Link>
        </Button>
      ) : null}
    </div>
  )
}

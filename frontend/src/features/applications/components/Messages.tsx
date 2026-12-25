import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { StatusChip } from '@/shared/components/StatusChip'
import { useLang } from '@/shared/i18n/useLang'
import type { FlagCode, Issue, Warning } from '../types'

/** Errors (red) and warnings (amber) of a step, in the current language. */
export function StepMessages({ errors, warnings }: { errors: Issue[]; warnings: Warning[] }) {
  const { t } = useTranslation('applications')
  const lang = useLang()
  // The list stands under a long step (a map, photos), out of view when "save" is pressed.
  const problems = useRef<HTMLDivElement>(null)
  const codes = errors.map((e) => `${e.code}-${e.field}`).join()
  useEffect(() => {
    if (codes) problems.current?.scrollIntoView?.({ block: 'center' })
  }, [codes])
  return (
    <div className="grid gap-2">
      {errors.length > 0 ? (
        <div ref={problems} role="alert" className="rounded-xl border border-bad bg-bad/10 p-3">
          <p className="m-0 text-sm font-semibold text-bad">{t('wizard.errorsTitle')}</p>
          <ul className="m-0 mt-1 list-disc ps-5 text-sm">
            {errors.map((e, i) => (
              <li key={`${e.code}-${e.field}-${i}`}>
                {lang === 'bn' ? e.message_bn : e.message_en}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {warnings.length > 0 ? (
        <div role="status" className="rounded-xl border border-warn bg-warn/10 p-3">
          <p className="m-0 text-sm font-semibold">{t('wizard.warningsTitle')}</p>
          <ul className="m-0 mt-1 list-disc ps-5 text-sm">
            {warnings.map((w) => (
              <li key={w.flag}>{lang === 'bn' ? w.message_bn : w.message_en}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

export function FlagChips({ flags }: { flags: FlagCode[] }) {
  const { t } = useTranslation('applications')
  if (flags.length === 0) return <span className="text-muted">—</span>
  return (
    <span className="flex flex-wrap gap-1">
      {flags.map((f) => (
        <StatusChip
          key={f}
          variant={f === 'AGE_CHECK' || f === 'CHASSIS_NOT_IN_MASTER' ? 'critical' : 'warning'}
        >
          {t(`flag.${f}`)}
        </StatusChip>
      ))}
    </span>
  )
}

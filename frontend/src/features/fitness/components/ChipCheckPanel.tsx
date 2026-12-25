import { useTranslation } from 'react-i18next'
import { ChipTapPanel } from '@/features/tags/components/ChipTapPanel'
import { OutcomeChip } from '@/features/tags/components/chips'
import { useReason } from '@/features/tags/components/useReason'
import { useChipCheck } from '../api/fitnessApi'
import type { Inspection } from '../types'

/** X13.2: the chassis chip check of a fitness inspection. Shown when the chassis has a chip;
 * while DSCC does not require the check (X16) the tap is optional.
 * The inspector taps the chip; the server decides and keeps the result (it is never typed in). A
 * failed chip fails the inspection and freezes the chassis, and the result is final. */
export function ChipCheckPanel({ data }: { data: Inspection }) {
  const { t } = useTranslation('fitness')
  const reason = useReason()
  const check = useChipCheck(data.id)
  const chip = data.chip_check
  if (!chip?.required && !chip?.present) return null
  const stored = chip.result
  const open = data.completed_at === null
  return (
    <section
      className="grid gap-2 rounded-xl border border-line bg-surface p-3"
      data-testid="chip-check"
      aria-label={t('chip.title')}
    >
      <h4 className="m-0 text-sm font-semibold">{t('chip.title')}</h4>
      {stored ? (
        <div className="flex flex-wrap items-center gap-2 text-sm" role="status">
          <OutcomeChip outcome={stored.outcome} />
          {stored.outcome === 'PASS' ? (
            <span>{t('chip.passed')}</span>
          ) : (
            <span>
              {reason(stored.reason)} · {t('chip.failedHint')}
            </span>
          )}
        </div>
      ) : open ? (
        <>
          <p className="m-0 text-sm text-muted">
            {t(chip.required ? 'chip.hint' : 'chip.optional')}
          </p>
          <ChipTapPanel run={(url) => check.mutateAsync(url)} />
        </>
      ) : (
        <p className="m-0 text-sm text-muted">{t('chip.notChecked')}</p>
      )}
    </section>
  )
}

import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { StatusChip } from '@/shared/components/StatusChip'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { STEP_ORDER, type StepName } from '../../types'
import { FlagChips } from '../Messages'
import { PlateZoneNote } from '../PlateZoneNote'
import type { StepProps } from '../StepContext'

interface Props extends StepProps {
  onGo: (step: StepName) => void
  onSubmit: () => void
  submitting: boolean
  submitError: string | null
}

function Block({
  title,
  step,
  onGo,
  children,
}: {
  title: string
  step: StepName
  onGo: (s: StepName) => void
  children: React.ReactNode
}) {
  const { t } = useTranslation('applications')
  return (
    <section aria-label={title} className="grid gap-1 rounded-xl border border-line bg-surface p-3">
      <div className="flex items-center justify-between">
        <h3 className="m-0 text-sm font-semibold">{title}</h3>
        <Button variant="ghost" size="sm" onClick={() => onGo(step)}>
          {t('review.edit')}
        </Button>
      </div>
      <div className="text-sm">{children}</div>
    </section>
  )
}

/** Schedule I summary, flags, declaration and Submit. Submit stays off until every step is valid. */
export function ReviewStep({
  draft,
  value,
  saving,
  onChange,
  onGo,
  onSubmit,
  submitting,
  submitError,
}: Props) {
  const { t } = useTranslation('applications')
  const { t: tf } = useTranslation('fleet')
  const lang = useLang()
  const digits = (v: string | number | null | undefined) =>
    lang === 'bn' ? toBnDigits(String(v ?? '')) : String(v ?? '')
  const form = draft.form_data
  const name = (s?: { name_bn: string; name_en: string }) =>
    s ? (lang === 'bn' ? s.name_bn : s.name_en || s.name_bn) : '—'
  const owner = form.owner?.summary
  const vehicle = form.vehicle?.summary
  const zone = form.zone_garage?.zone_summary
  const garage = form.zone_garage?.garage?.summary
  const drivers: Array<{
    shift: string
    who: string
    summary?: { name_bn: string; name_en: string }
  }> = form.drivers?.drivers ?? []
  const docs: Array<{ key: string }> = form.documents?.items ?? []
  const warnings = STEP_ORDER.flatMap((s) => draft.steps[s]?.warnings ?? [])
  const blocking = STEP_ORDER.filter((s) => s !== 'declaration').flatMap((s) =>
    draft.steps[s]?.saved ? draft.steps[s].errors : [],
  )
  const signed = Boolean(value.signed)
  const complete = draft.valid && signed

  return (
    <div className="grid gap-3">
      <Block title={t('review.owner')} step="owner" onGo={onGo}>
        {name(owner)} · <span dir="ltr">{digits(owner?.nid) || '—'}</span>
      </Block>
      <Block title={t('review.vehicle')} step="vehicle" onGo={onGo}>
        <span dir="ltr">{vehicle?.chassis_no ?? '—'}</span> · {digits(vehicle?.capacity)} ·{' '}
        {form.vehicle?.mode === 'existing' ? t('review.existingVehicle') : t('review.newVehicle')}
      </Block>
      <Block title={t('review.zone')} step="zone_garage" onGo={onGo}>
        {zone ? `${zone.code} · ${name(zone)}` : '—'} · {name(garage)}
        <PlateZoneNote zone={form.zone_garage?.plate_zone} />
      </Block>
      <Block title={t('review.drivers')} step="drivers" onGo={onGo}>
        {drivers.length === 0
          ? t('review.noDriver')
          : drivers.map((d, i) => (
              <span key={i} className="me-3 inline-flex items-center gap-1">
                <StatusChip variant="neutral">{tf(`shift.${d.shift}`)}</StatusChip>
                {d.who === 'owner' ? t('review.owner_driver') : name(d.summary)}
              </span>
            ))}
      </Block>
      <Block title={t('review.documents')} step="documents" onGo={onGo}>
        {digits(docs.length)} · {t('review.receipt')}{' '}
        {form.documents?.receipt_no || draft.form_purchase?.receipt_no || '—'}
      </Block>

      <section
        aria-label={t('review.flags')}
        className="grid gap-2 rounded-xl border border-line bg-surface p-3"
      >
        <h3 className="m-0 text-sm font-semibold">{t('review.flags')}</h3>
        {blocking.length > 0 ? (
          <div role="alert" className="rounded-lg border border-bad bg-bad/10 p-2 text-sm">
            <p className="m-0 font-semibold text-bad">{t('review.blocking')}</p>
            <ul className="m-0 mt-1 list-disc ps-5">
              {blocking.map((e, i) => (
                <li key={`${e.code}-${i}`}>{lang === 'bn' ? e.message_bn : e.message_en}</li>
              ))}
            </ul>
          </div>
        ) : null}
        {warnings.length > 0 ? (
          <div role="status" className="rounded-lg border border-warn bg-warn/10 p-2 text-sm">
            <FlagChips flags={[...new Set(warnings.map((w) => w.flag))]} />
            <ul className="m-0 mt-1 list-disc ps-5">
              {warnings.map((w, i) => (
                <li key={`${w.flag}-${i}`}>{lang === 'bn' ? w.message_bn : w.message_en}</li>
              ))}
            </ul>
          </div>
        ) : blocking.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('review.noFlags')}</p>
        ) : null}
      </section>

      <section
        aria-label={t('review.declarationTitle')}
        className="grid gap-2 rounded-xl border border-line bg-surface p-3"
      >
        <h3 className="m-0 text-sm font-semibold">{t('review.declarationTitle')}</h3>
        <p className="m-0 text-sm">{t('review.declaration')}</p>
        <label className="flex min-h-11 items-center gap-2">
          <input
            type="checkbox"
            checked={signed}
            onChange={(e) => onChange({ signed: e.target.checked }, { save: true })}
          />
          {t('review.signed')}
        </label>
      </section>

      {submitError ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {submitError}
        </p>
      ) : null}
      {!complete ? <p className="m-0 text-sm text-muted">{t('review.incomplete')}</p> : null}
      <div>
        <Button onClick={onSubmit} disabled={!complete || submitting || saving}>
          {submitting ? t('review.submitting') : t('review.submit')}
        </Button>
      </div>
    </div>
  )
}

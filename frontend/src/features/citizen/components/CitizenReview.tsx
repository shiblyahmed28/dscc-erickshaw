import { useTranslation } from 'react-i18next'
import { StepMessages } from '@/features/applications/components/Messages'
import { PlateZoneNote } from '@/features/applications/components/PlateZoneNote'
import type { StepProps } from '@/features/applications/components/StepContext'
import { STEP_ORDER, type StepName } from '@/features/applications/types'
import { Button } from '@/shared/components/ui/button'
import { StatusChip } from '@/shared/components/StatusChip'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

interface Props extends StepProps {
  onGo: (step: StepName) => void
  onConfirm: () => void
  confirming: boolean
  confirmError: string | null
  fee: string | null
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
  const { t } = useTranslation('citizen')
  return (
    <section aria-label={title} className="grid gap-1 rounded-xl border border-line bg-surface p-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="m-0 text-sm font-semibold">{title}</h3>
        <Button variant="ghost" size="sm" className="min-h-11" onClick={() => onGo(step)}>
          {t('review.edit')}
        </Button>
      </div>
      <div className="text-sm">{children}</div>
    </section>
  )
}

/** Summary, the Schedule I declaration (a checkbox online) and the confirm button. */
export function CitizenReview({
  draft,
  value,
  saving,
  onChange,
  onGo,
  onConfirm,
  confirming,
  confirmError,
  fee,
}: Props) {
  const { t } = useTranslation('citizen')
  const { t: tf } = useTranslation('fleet')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const form = draft.form_data
  const name = (s?: { name_bn: string; name_en: string }) =>
    s ? (lang === 'bn' ? s.name_bn : s.name_en || s.name_bn) : '—'
  const vehicle = form.vehicle?.summary
  const zone = form.zone_garage?.zone_summary
  const garage = form.zone_garage?.garage?.summary
  const drivers: Array<{
    shift: string
    who: string
    summary?: { name_bn: string; name_en: string }
  }> = form.drivers?.drivers ?? []
  const docs: unknown[] = form.documents?.items ?? []
  const warnings = STEP_ORDER.flatMap((s) => draft.steps[s]?.warnings ?? [])
  const blocking = STEP_ORDER.filter((s) => s !== 'declaration').flatMap((s) =>
    draft.steps[s]?.saved ? draft.steps[s].errors : [],
  )
  const signed = Boolean(value.signed)
  const complete = draft.valid && signed

  return (
    <div className="grid gap-3">
      <Block title={ta('review.vehicle')} step="vehicle" onGo={onGo}>
        <span dir="ltr">{vehicle?.chassis_no ?? '—'}</span>
      </Block>
      <Block title={ta('review.zone')} step="zone_garage" onGo={onGo}>
        {zone ? `${zone.code} · ${name(zone)}` : '—'} · {name(garage)}
        <PlateZoneNote zone={form.zone_garage?.plate_zone} />
      </Block>
      <Block title={ta('review.drivers')} step="drivers" onGo={onGo}>
        {drivers.length === 0
          ? t('review.noDrivers')
          : drivers.map((d, i) => (
              <span key={i} className="me-3 inline-flex items-center gap-1">
                <StatusChip variant="neutral">{tf(`shift.${d.shift}`)}</StatusChip>
                {d.who === 'owner' ? t('review.you') : name(d.summary)}
              </span>
            ))}
      </Block>
      <Block title={ta('review.documents')} step="documents" onGo={onGo}>
        {formatNumber(docs.length, lang)}
      </Block>

      {blocking.length > 0 ? (
        <StepMessages errors={blocking} warnings={[]} />
      ) : warnings.length > 0 ? (
        <StepMessages errors={[]} warnings={warnings} />
      ) : null}

      <section
        aria-label={ta('review.declarationTitle')}
        className="grid gap-2 rounded-xl border border-line bg-surface p-3"
      >
        <h3 className="m-0 text-sm font-semibold">{ta('review.declarationTitle')}</h3>
        <p className="m-0 text-sm">{ta('review.declaration')}</p>
        <label className="flex min-h-11 items-center gap-2">
          <input
            type="checkbox"
            checked={signed}
            onChange={(e) => onChange({ signed: e.target.checked }, { save: true })}
          />
          {t('review.declare')}
        </label>
      </section>

      {fee ? (
        <p className="m-0 rounded-xl border border-line bg-soft p-3 text-sm">
          {t('review.feeNote', { amount: formatMoney(fee, lang) })}
        </p>
      ) : null}
      {confirmError ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {confirmError}
        </p>
      ) : null}
      {!complete ? <p className="m-0 text-sm text-muted">{ta('review.incomplete')}</p> : null}
      <Button
        className="min-h-12 w-full"
        onClick={onConfirm}
        disabled={!complete || confirming || saving}
      >
        {confirming ? t('review.confirming') : fee ? t('review.confirmPay') : t('review.confirm')}
      </Button>
    </div>
  )
}

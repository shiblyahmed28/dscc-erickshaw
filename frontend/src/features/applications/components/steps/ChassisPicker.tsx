import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { TextField } from '@/features/iam/components/fields'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useWizardChassis, type ChassisMatch } from '../../api/applicationApi'
import { useWizardMode } from '../WizardMode'

/** Search the DSCC chassis list. Staff search by part of a chassis or motor number; a citizen must
 * type the whole chassis number and sees no motor number or status (X1.1 review). */
export function ChassisPicker({
  applicationId,
  saving,
  onPick,
  onManual,
}: {
  applicationId: string
  saving: boolean
  onPick: (match: ChassisMatch) => void
  onManual: () => void
}) {
  const { t } = useTranslation('applications')
  const citizen = useWizardMode() === 'citizen'
  const lang = useLang()
  const [term, setTerm] = useState('')
  const found = useWizardChassis(term, applicationId)
  const rows = found.data?.results ?? []
  const long = term.trim().length >= 4

  return (
    <section
      className="grid gap-2 rounded-xl border border-line bg-surface p-4"
      aria-label={t('vehicle.chassis.title')}
    >
      <h3 className="m-0 text-sm font-semibold">{t('vehicle.chassis.title')}</h3>
      <TextField
        label={t(citizen ? 'vehicle.chassis.searchFull' : 'vehicle.chassis.search')}
        hint={t(citizen ? 'vehicle.chassis.searchFullHint' : 'vehicle.chassis.searchHint')}
        value={term}
        autoComplete="off"
        dir="ltr"
        onChange={(e) => setTerm(e.target.value)}
      />
      {long && rows.length > 0 ? (
        <ul className="m-0 grid list-none gap-2 p-0">
          {rows.map((c) => (
            <li
              key={c.id}
              data-testid={`chassis-${c.id}`}
              className="grid gap-1 rounded-md border border-line p-2"
            >
              <span className="flex flex-wrap items-center gap-2">
                <strong dir="ltr">{c.chassis_no}</strong>
                {c.motor_no ? (
                  <span className="font-mono text-xs text-muted" dir="ltr">
                    {c.motor_no}
                  </span>
                ) : null}
                {c.selectable ? (
                  <Button size="sm" className="ms-auto" disabled={saving} onClick={() => onPick(c)}>
                    {t('vehicle.chassis.use')}
                  </Button>
                ) : null}
              </span>
              <span className="text-xs text-muted">
                {pickLang(c as unknown as Record<string, unknown>, 'manufacturer_name', lang)}
                {c.model ? ` · ${c.model}` : ''}
                {c.manufacture_year
                  ? ` · ${formatNumber(c.manufacture_year, lang).replace(/,/g, '')}`
                  : ''}
                {c.colour ? ` · ${c.colour}` : ''} ·{' '}
                {t('vehicle.chassis.passengers', {
                  count: formatNumber(c.passenger_capacity, lang),
                })}
              </span>
              {!c.selectable ? (
                <p role="status" className="m-0 text-sm text-bad">
                  {t(`vehicle.chassis.reason.${c.reason}`)}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      {long && rows.length === 0 && !found.isFetching && found.isSuccess ? (
        <p className="m-0 text-sm text-muted">
          {t(citizen ? 'vehicle.chassis.noneFull' : 'vehicle.chassis.none')}
        </p>
      ) : null}
      <div>
        <Button variant="outline" onClick={onManual}>
          {t('vehicle.chassis.manual')}
        </Button>
      </div>
    </section>
  )
}

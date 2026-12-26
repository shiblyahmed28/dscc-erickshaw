import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { StatusChip } from '@/shared/components/StatusChip'
import { formatNumber, pickLang, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { BaseMap } from '@/shared/map/BaseMap'
import { boundsOf } from '@/shared/map/geo'
import { PlacesLayer } from '@/features/garages/components/PlacesLayer'
import { useWizardGarages, useWizardZones } from '../../api/applicationApi'
import { StepMessages } from '../Messages'
import { PlateZoneNote } from '../PlateZoneNote'
import type { StepProps } from '../StepContext'
import { useWizardMode } from '../WizardMode'

/** Requested zone (colour cards with quota use) and the garage, picked from the approved garages
 * that still have a free place. A garage cannot be added here (X2.2); a new one is approved by DSCC
 * first. */
export function ZoneGarageStep({ value, info, saving, onChange }: StepProps) {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const zones = useWizardZones()
  const garages = useWizardGarages()
  const citizen = useWizardMode() === 'citizen'
  const garage = (value.garage ?? {}) as Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any -- step data
  const summary = garage.summary as
    { garage_no?: string; name_bn: string; name_en: string } | undefined
  const picked = Boolean(garage.mode && summary)
  const num = (n: number) => formatNumber(n, lang)

  const geo = {
    type: 'FeatureCollection' as const,
    features: (garages.data ?? []).map((g) => ({
      type: 'Feature' as const,
      id: g.id,
      properties: { name_bn: g.name_bn, name_en: g.name_en, colour_hex: g.colour_hex },
      geometry: { type: 'Point' as const, coordinates: [g.lon, g.lat] },
    })),
  }

  return (
    <div className="grid gap-5">
      <section className="grid gap-2" aria-label={t('zone.title')}>
        <h3 className="m-0 text-sm font-semibold">{t('zone.title')}</h3>
        {value.zone_from_address || value.zone_from_garage ? (
          <p className="m-0 text-xs text-muted">
            {t(value.zone_from_address ? 'zone.fromAddress' : 'zone.fromGarage')}
          </p>
        ) : null}
        <PlateZoneNote zone={value.plate_zone} />
        <div
          role="radiogroup"
          aria-label={t('zone.title')}
          className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"
        >
          {(zones.data ?? []).map((z) => {
            const selected = value.op_zone_id === z.id
            return (
              <button
                key={z.id}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => onChange({ ...value, op_zone_id: z.id }, { save: true })}
                className={`grid min-h-24 content-start gap-1 rounded-xl border p-3 text-start ${selected ? 'border-brand bg-soft ring-2 ring-brand' : 'border-line bg-surface'}`}
              >
                <span className="flex items-center gap-2 font-semibold">
                  <span
                    aria-hidden
                    className="size-4 rounded-full border border-line"
                    style={{ backgroundColor: z.colour_hex }}
                  />
                  {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                  {z.is_sample ? (
                    <StatusChip variant="warning">{t('zone.sample')}</StatusChip>
                  ) : null}
                </span>
                <span className="text-xs text-muted">
                  {lang === 'bn' ? z.area_code_bn : z.area_code_en} ·{' '}
                  {lang === 'bn' ? z.colour_name_bn : z.colour_name_en}
                </span>
                <span className="text-xs">
                  {z.quota === null
                    ? t('zone.noQuota')
                    : t('zone.quota', { used: num(z.used), quota: num(z.quota) })}
                </span>
              </button>
            )
          })}
        </div>
      </section>

      <section className="grid gap-3" aria-label={t('zone.garage')}>
        <h3 className="m-0 text-sm font-semibold">{t('zone.garage')}</h3>
        {picked ? (
          <div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3">
            <span className="font-semibold">
              {summary?.garage_no ? `${summary.garage_no} · ` : ''}
              {lang === 'bn' ? summary?.name_bn : summary?.name_en || summary?.name_bn}
            </span>
            <span className="text-xs text-muted">{t('zone.existing')}</span>
            <Button
              variant="ghost"
              size="sm"
              className="ms-auto"
              onClick={() => onChange({ ...value, garage: {} }, { save: true })}
            >
              {t('zone.change')}
            </Button>
          </div>
        ) : (
          <>
            <BaseMap label={t('zone.pickOnMap')} bounds={boundsOf(geo)} className="h-[300px]">
              <PlacesLayer
                data={geo}
                labelOf={(p) => String(lang === 'bn' ? p.name_bn : p.name_en)}
              />
            </BaseMap>
            {(garages.data ?? []).length === 0 && !garages.isLoading ? (
              <p className="m-0 text-sm text-muted">{t('zone.noGarages')}</p>
            ) : (
              <ul
                className="m-0 grid max-h-64 list-none gap-1 overflow-auto p-0"
                aria-label={t('zone.existing')}
              >
                {(garages.data ?? []).map((g) => (
                  <li
                    key={g.id}
                    className="flex flex-wrap items-center gap-2 rounded-md border border-line bg-surface p-2"
                  >
                    <strong>{g.garage_no}</strong>
                    <span>{pickLang(g as unknown as Record<string, unknown>, 'name', lang)}</span>
                    <span className="text-xs text-muted">
                      {formatZone(g.op_zone_code, lang)} · {num(g.ward_number)}
                    </span>
                    {/* X7.3: the licence number — what stands where the approval number was */}
                    {g.licence_no ? (
                      <span className="text-xs text-muted" data-testid={`garage-licence-${g.id}`}>
                        {t('zone.licence')} {g.licence_no}
                      </span>
                    ) : null}
                    <span className="text-xs" data-testid={`garage-free-${g.id}`}>
                      {g.free_places === null
                        ? t('zone.noLimit')
                        : t('zone.freePlaces', { count: num(g.free_places) })}
                      {citizen || !g.status
                        ? ''
                        : ` · ${t(`zone.garageStatus.${g.status}`, { defaultValue: g.status })}`}
                    </span>
                    <Button
                      size="sm"
                      className="ms-auto"
                      disabled={saving}
                      onClick={() =>
                        onChange(
                          { ...value, garage: { mode: 'existing', garage_id: g.id } },
                          { save: true },
                        )
                      }
                    >
                      {t('zone.useGarage')}
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </section>
      {info?.saved ? <StepMessages errors={info.errors} warnings={info.warnings} /> : null}
    </div>
  )
}

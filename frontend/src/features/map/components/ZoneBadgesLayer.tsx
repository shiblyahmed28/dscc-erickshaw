import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Marker, Popup } from 'react-leaflet'
import { Can } from '@/shared/auth/Can'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { badgeIcon, compactBadgeIcon } from '../lib/badge'
import type { MapZone } from '../types'

interface Props {
  zones: MapZone[]
  /** Hours of the "observed" window, shown in the popup (from the rules, never a constant). */
  observedHours?: number
  /** The dashboard card filters by zone on click; the map page opens a popup. */
  onSelect?: (zone: MapZone) => void
  /** Small badges for a small map. */
  compact?: boolean
}

/** One badge per zone at its label point; the numbers come from `/reports/map-summary/`, the same
 * source as the dashboard. */
export function ZoneBadgesLayer({ zones, observedHours, onSelect, compact }: Props) {
  const { t } = useTranslation('map')
  const lang = useLang()
  const n = (v: number) => formatNumber(v, lang)
  return (
    <>
      {zones
        .filter((z) => z.label_point)
        .map((z) => (
          <Marker
            key={z.op_zone_id}
            position={[z.label_point?.lat ?? 0, z.label_point?.lon ?? 0]}
            icon={
              compact
                ? compactBadgeIcon(z, lang)
                : badgeIcon(z, lang, { observed: t('badge.observed') })
            }
            eventHandlers={onSelect ? { click: () => onSelect(z) } : undefined}
            keyboard
            title={`${z.code} ${pickLang(z as unknown as Record<string, unknown>, 'name', lang)}`}
          >
            {onSelect ? null : (
              <Popup minWidth={220}>
                <div className="grid gap-1 text-sm">
                  <strong>
                    {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                  </strong>
                  <span>
                    {t('badge.registered')}: {n(z.registered)}
                    {z.quota ? ` / ${n(z.quota)}` : ''}
                  </span>
                  <span>
                    {t('badge.eligible')}: {n(z.eligible)}
                  </span>
                  <span>
                    {t('badge.observed')}
                    {observedHours
                      ? ` (${t('badge.hours', { hours: n(observedHours) })})`
                      : ''}: {n(z.observed)}
                  </span>
                  <span>
                    {t('badge.active')}: {n(z.active)}
                  </span>
                  <Can perm="page.zone_dashboard">
                    <Link to={`/zones/${z.code}`} className="font-semibold">
                      {t('badge.open')}
                    </Link>
                  </Can>
                </div>
              </Popup>
            )}
          </Marker>
        ))}
    </>
  )
}

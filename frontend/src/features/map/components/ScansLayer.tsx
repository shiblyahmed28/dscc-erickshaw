import { useTranslation } from 'react-i18next'
import { CircleMarker, Tooltip } from 'react-leaflet'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { ScanPoint } from '../types'

const RED = '#d62839'
const GREEN = '#0b6b4f'

/** Recent scans as points: fading with age, red when the scan was out of zone or on a restricted road. */
export function ScansLayer({ points }: { points: ScanPoint[] | undefined }) {
  const { t } = useTranslation('map')
  const lang = useLang()
  return (
    <>
      {(points ?? []).map((p, i) => {
        const fade = Math.max(0.25, 1 - p.age_minutes / (60 * 24))
        return (
          <CircleMarker
            key={`${p.plate_no_en}-${i}`}
            center={[p.lat, p.lon]}
            radius={p.out_of_zone ? 8 : 6}
            pathOptions={{
              color: p.out_of_zone ? RED : GREEN,
              fillColor: p.out_of_zone ? RED : GREEN,
              fillOpacity: fade,
              opacity: fade,
              weight: 2,
            }}
          >
            <Tooltip>
              {lang === 'bn' ? p.plate_no_bn : p.plate_no_en} ·{' '}
              {p.out_of_zone ? t('scan.outOfZone') : t('scan.ok')} ·{' '}
              {t('scan.age', { minutes: formatNumber(p.age_minutes, lang) })}
            </Tooltip>
          </CircleMarker>
        )
      })}
    </>
  )
}

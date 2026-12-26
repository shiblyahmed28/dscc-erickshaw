import { useTranslation } from 'react-i18next'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

/** B-126: the zone of the review comes from the owner's address, the plate's zone from the garage.
 * The server sends `plate_zone` only when the two differ. */
export function PlateZoneNote({ zone }: { zone: unknown }) {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const z = zone as { code: string; name_bn: string; name_en: string } | null | undefined
  if (!z?.code) return null
  return (
    <p role="note" className="m-0 text-sm">
      {t('zone.plateZone', {
        zone: `${z.code} · ${pickLang(z as unknown as Record<string, unknown>, 'name', lang)}`,
      })}
    </p>
  )
}

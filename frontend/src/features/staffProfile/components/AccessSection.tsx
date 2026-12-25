import { useTranslation } from 'react-i18next'
import { useZones } from '@/features/geo/api/geoApi'
import { useMe } from '@/shared/auth/useMe'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

/** "My profile": the roles in force and the zones they reach (read only). */
export function AccessSection() {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const me = useMe().data
  const zoneIds = new Set(
    Object.values(me?.scopes ?? {})
      .flat()
      .filter((s) => s.type === 'OP_ZONE')
      .flatMap((s) => s.ids),
  )
  const zones = useZones(zoneIds.size > 0)
  if (!me) return null
  const name = (row: object) => pickLang(row as Record<string, unknown>, 'name', lang)
  const mine = (zones.data ?? []).filter((z) => zoneIds.has(z.id)).map(name)
  return (
    <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
      <h2 className="m-0 text-base font-semibold">{t('staff.access')}</h2>
      <dl className="m-0 grid gap-2 sm:grid-cols-2">
        <div>
          <dt className="text-xs text-muted">{t('staff.roles')}</dt>
          <dd className="m-0">{(me.roles ?? []).map(name).join(', ') || '—'}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t('staff.zones')}</dt>
          <dd className="m-0">
            {mine.join(', ') || (me.all_scope_codes.length > 0 ? t('staff.allZones') : '—')}
          </dd>
        </div>
      </dl>
    </section>
  )
}

import { useTranslation } from 'react-i18next'
import { Link, Navigate } from 'react-router'
import { useZones } from '@/features/geo/api/geoApi'
import { useAccess } from '@/shared/auth/useAccess'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

/** `/zone-dashboard`: straight to the user's only zone, or a list of the zones they may open. */
export default function ZoneIndexPage() {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const access = useAccess()
  const zones = useZones()
  if (zones.isLoading || !access.ready) return <LoadingState />
  const scoped = access.isAll('page.zone_dashboard')
    ? null
    : new Set(
        access.scopesOf('page.zone_dashboard').flatMap((s) => (s.type === 'OP_ZONE' ? s.ids : [])),
      )
  const mine = (zones.data ?? []).filter((z) => scoped === null || scoped.has(z.id))
  const only = mine.length === 1 ? mine[0] : undefined
  if (only) return <Navigate to={`/zones/${only.code}`} replace />
  return (
    <div className="grid gap-4">
      <PageHeader title={t('zone.index')} />
      <ul className="m-0 grid list-none gap-2 p-0">
        {mine.map((z) => (
          <li key={z.id}>
            <Link
              to={`/zones/${z.code}`}
              className="flex min-h-11 items-center gap-2 rounded-xl border border-line bg-surface p-3"
            >
              <span
                aria-hidden
                className="size-4 rounded-full border border-line"
                style={{ backgroundColor: z.colour_hex }}
              />
              {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

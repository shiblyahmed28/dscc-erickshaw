import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CircleMarker, GeoJSON, Marker, Popup, Tooltip } from 'react-leaflet'
import L from 'leaflet'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { BaseMap } from '@/shared/map/BaseMap'
import { useFleetMap } from '../api/policeApi'
import { FITNESS_STATES, type FitnessState } from '../types'

// Colours come from the theme variables (resolved when the map is drawn, so each theme and the
// dark mode have their own). A last-resort value is used only where the variable cannot be read
// (a test). Colour is never the only signal: the tooltip and popup list the counts.
const VARS: Record<FitnessState, [string, string]> = {
  VALID: ['--good', '#1a8f5a'],
  EXPIRING: ['--warn', '#c98a00'],
  EXPIRED: ['--bad', '#d62839'],
  NONE: ['--muted', '#5a6b63'],
}

function themeColour(name: string, fallback: string): string {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || fallback
}

function colours(): { state: Record<FitnessState, string>; outline: string } {
  return {
    state: Object.fromEntries(FITNESS_STATES.map((s) => [s, themeColour(...VARS[s])])) as Record<
      FitnessState,
      string
    >,
    outline: themeColour('--ink', '#10231b'),
  }
}
// a divIcon, not Leaflet's default image marker (bundlers break its image paths)
const PLACE_ICON = L.divIcon({
  html: '<div class="grid size-7 place-items-center rounded-md border-2 border-black bg-white text-xs font-bold text-black shadow">P</div>',
  className: 'dscc-place',
  iconSize: [28, 28],
})

/** `/police/map`: the police divisions, the inspection places and the garages coloured by the
 * worst fitness state of the vehicles kept there. Cut by the officer's division scope. */
export default function FleetMapPage() {
  const { t } = useTranslation('police')
  const lang = useLang()
  const apiError = useApiError()
  const [states, setStates] = useState<readonly FitnessState[]>(FITNESS_STATES)
  const q = useFleetMap(states)
  const palette = colours()
  const data = q.data
  const bounds = useMemo(() => {
    if (!data) return null
    const group = L.featureGroup()
    for (const d of data.divisions) if (d.boundary) group.addLayer(L.geoJSON(d.boundary as never))
    for (const g of data.garages) group.addLayer(L.marker([g.lat, g.lon]))
    for (const p of data.places) group.addLayer(L.marker([p.lat, p.lon]))
    const b = group.getBounds()
    return b.isValid() ? b : null
  }, [data])
  const toggle = (s: FitnessState) =>
    setStates((cur) => {
      const next = cur.includes(s) ? cur.filter((x) => x !== s) : [...cur, s]
      return next.length === 0 ? cur : next // keep at least one state
    })
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const name = (x: { name_bn: string; name_en: string }) => (lang === 'bn' ? x.name_bn : x.name_en)
  return (
    <div className="grid gap-4">
      <PageHeader title={t('map.title')} />
      <fieldset className="flex flex-wrap gap-4 border-0 p-0">
        <legend className="mb-1 text-sm font-semibold">{t('map.show')}</legend>
        {FITNESS_STATES.map((s) => (
          <label key={s} className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-5"
              checked={states.includes(s)}
              onChange={() => toggle(s)}
            />
            <span
              aria-hidden="true"
              className="inline-block size-3 rounded-full"
              style={{ background: palette.state[s] }}
            />
            {t(`fitness.${s}`)}
          </label>
        ))}
      </fieldset>
      {q.isLoading || !data ? (
        <LoadingState />
      ) : (
        <>
          <BaseMap label={t('map.title')} bounds={bounds} className="h-[520px]">
            {data.divisions.map((d) =>
              d.boundary ? (
                <GeoJSON
                  key={`${d.id}:${data.date}`}
                  data={d.boundary as never}
                  style={{ color: palette.outline, weight: 2, fillOpacity: 0.04, dashArray: '6 4' }}
                >
                  <Tooltip sticky>{name(d)}</Tooltip>
                </GeoJSON>
              ) : null,
            )}
            {data.garages.map((g) => (
              <CircleMarker
                key={g.id}
                center={[g.lat, g.lon]}
                radius={Math.min(22, 7 + Math.sqrt(g.total) * 2)}
                pathOptions={{
                  color: palette.outline,
                  weight: 1.5,
                  fillColor: palette.state[g.worst],
                  fillOpacity: 0.85,
                }}
              >
                <Tooltip>
                  {name(g)} · {formatNumber(g.total, lang)}
                </Tooltip>
                <Popup>
                  <strong>{name(g)}</strong>
                  <ul className="m-0 mt-1 list-none p-0">
                    {FITNESS_STATES.map((s) => (
                      <li key={s}>
                        {t(`fitness.${s}`)}: {formatNumber(g.counts[s], lang)}
                      </li>
                    ))}
                  </ul>
                </Popup>
              </CircleMarker>
            ))}
            {data.places.map((p) => (
              <Marker key={p.id} position={[p.lat, p.lon]} icon={PLACE_ICON} title={name(p)}>
                <Popup>
                  <strong>{name(p)}</strong>
                  <div>{lang === 'bn' ? p.address_bn : p.address_en}</div>
                  <div className="text-xs">{t('map.place')}</div>
                </Popup>
              </Marker>
            ))}
          </BaseMap>
          <p className="m-0 text-sm text-muted" data-testid="map-summary">
            {t('map.summary', {
              garages: formatNumber(data.garages.length, lang),
              places: formatNumber(data.places.length, lang),
              days: formatNumber(data.window_days, lang),
            })}
          </p>
          {data.places.length === 0 ? (
            <p className="m-0 text-sm text-muted">{t('map.noPlaces')}</p>
          ) : null}
        </>
      )}
    </div>
  )
}

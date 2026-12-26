import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CircleMarker, Polygon, useMapEvents } from 'react-leaflet'
import { toast } from 'sonner'
import { GeoJsonInput } from '@/features/geo/components/GeoJsonInput'
import { parseGeometry } from '@/features/geo/geojson'
import { TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { BaseMap } from '@/shared/map/BaseMap'
import type { LonLat } from '@/shared/map/LocationPicker'
import { polygonOf } from '../corners'
import { type RideArea, useSaveArea } from '../api/rideApi'
import { AreaShapes } from './AreaShapes'

function ClickCorners({ onAdd }: { onAdd: (corner: LonLat) => void }) {
  useMapEvents({
    click(e) {
      onAdd({ lon: Number(e.latlng.lng.toFixed(6)), lat: Number(e.latlng.lat.toFixed(6)) })
    },
  })
  return null
}

/** A service area: drawn corner by corner on the map, or a GeoJSON shape. */
export function AreaForm({ area, onClose }: { area: RideArea | null; onClose: () => void }) {
  const { t } = useTranslation('ride')
  const apiError = useApiError()
  const save = useSaveArea()
  const [code, setCode] = useState(area?.code ?? '')
  const [bn, setBn] = useState(area?.name_bn ?? '')
  const [en, setEn] = useState(area?.name_en ?? '')
  const [active, setActive] = useState(area?.is_active ?? true)
  const [corners, setCorners] = useState<LonLat[]>([])
  const [text, setText] = useState('')
  const draw = (next: LonLat[]) => {
    setCorners(next)
    setText(polygonOf(next))
  }
  const shape = text.trim() === '' ? null : parseGeometry(text, 'polygons')
  const codeOk = /^[A-Z0-9_-]{2,20}$/.test(code)
  const ready = codeOk && bn.trim() && en.trim() && (shape === null ? area !== null : shape.ok)
  const title = area ? t('places.editArea') : t('places.newArea')
  return (
    <form
      aria-label={title}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (!ready) return
        save.mutate(
          {
            id: area?.id ?? null,
            body: {
              code,
              name_bn: bn.trim(),
              name_en: en.trim(),
              is_active: active,
              ...(shape ? { boundary: JSON.parse(text) as unknown } : {}),
            },
          },
          {
            onSuccess: () => {
              toast.success(t('places.saved'))
              onClose()
            },
            onError: (error: unknown) => toast.error(apiError(error)),
          },
        )
      }}
    >
      <h2 className="m-0 text-base font-semibold">{title}</h2>
      <p className="m-0 text-sm text-muted">{t('places.drawHelp')}</p>
      <BaseMap label={t('places.drawMap')}>
        {area ? <AreaShapes areas={[area]} /> : null}
        <ClickCorners onAdd={(c) => draw([...corners, c])} />
        {corners.length > 1 ? (
          <Polygon positions={corners.map((c) => [c.lat, c.lon] as [number, number])} />
        ) : null}
        {corners.map((c, i) => (
          <CircleMarker key={`${i}:${c.lat}:${c.lon}`} center={[c.lat, c.lon]} radius={5} />
        ))}
      </BaseMap>
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant="outline"
          disabled={corners.length === 0}
          onClick={() => draw(corners.slice(0, -1))}
        >
          {t('places.undoCorner')}
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={corners.length === 0}
          onClick={() => draw([])}
        >
          {t('places.clearCorners')}
        </Button>
      </div>
      <GeoJsonInput
        kind="polygons"
        value={text}
        optional={area !== null}
        onChange={(value) => {
          setCorners([])
          setText(value)
        }}
      />
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField
          label={t('places.code')}
          hint={t('places.codeHelp')}
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
        />
        <TextField label={t('places.nameBn')} value={bn} onChange={(e) => setBn(e.target.value)} />
        <TextField label={t('places.nameEn')} value={en} onChange={(e) => setEn(e.target.value)} />
      </div>
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input
          type="checkbox"
          className="size-5"
          checked={active}
          onChange={(e) => setActive(e.target.checked)}
        />
        {t('places.open')}
      </label>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" className="min-h-11" disabled={!ready || save.isPending}>
          {t('form.save')}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onClose}>
          {t('form.cancel')}
        </Button>
      </div>
    </form>
  )
}

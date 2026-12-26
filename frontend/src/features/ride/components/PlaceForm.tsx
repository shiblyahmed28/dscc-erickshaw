import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { toAsciiDigits } from '@/shared/i18n/format'
import { LocationPicker } from '@/shared/map/LocationPicker'
import { type RidePlace, useSavePlace } from '../api/rideApi'

const coordinate = (text: string): number | null => {
  const clean = toAsciiDigits(text).trim()
  return /^-?\d+(\.\d+)?$/.test(clean) ? Number(clean) : null
}

/** A landmark: its two names, and its point by a click on the map or typed. */
export function PlaceForm({ place, onClose }: { place: RidePlace | null; onClose: () => void }) {
  const { t } = useTranslation('ride')
  const apiError = useApiError()
  const save = useSavePlace()
  const [bn, setBn] = useState(place?.name_bn ?? '')
  const [en, setEn] = useState(place?.name_en ?? '')
  const [lat, setLat] = useState(place ? String(place.lat) : '')
  const [lng, setLng] = useState(place ? String(place.lng) : '')
  const [sort, setSort] = useState(String(place?.sort ?? 100))
  const [active, setActive] = useState(place?.is_active ?? true)
  const y = coordinate(lat)
  const x = coordinate(lng)
  const order = Number(toAsciiDigits(sort).trim())
  const ready = bn.trim() && en.trim() && y !== null && x !== null && Number.isInteger(order)
  const title = place ? t('places.editPlace') : t('places.newPlace')
  return (
    <form
      aria-label={title}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (!ready || y === null || x === null) return
        save.mutate(
          {
            id: place?.id ?? null,
            body: {
              name_bn: bn.trim(),
              name_en: en.trim(),
              lat: y,
              lng: x,
              sort: order,
              is_active: active,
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
      <p className="m-0 text-sm text-muted">{t('places.pickHelp')}</p>
      <LocationPicker
        label={t('places.pickMap')}
        value={x !== null && y !== null ? { lon: x, lat: y } : null}
        onChange={(p) => {
          setLat(String(p.lat))
          setLng(String(p.lon))
        }}
      />
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField label={t('places.nameBn')} value={bn} onChange={(e) => setBn(e.target.value)} />
        <TextField label={t('places.nameEn')} value={en} onChange={(e) => setEn(e.target.value)} />
        <TextField
          label={t('places.lat')}
          inputMode="decimal"
          value={lat}
          onChange={(e) => setLat(e.target.value)}
        />
        <TextField
          label={t('places.lng')}
          inputMode="decimal"
          value={lng}
          onChange={(e) => setLng(e.target.value)}
        />
        <TextField
          label={t('places.sort')}
          hint={t('places.sortHelp')}
          inputMode="numeric"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        />
        <label className="flex min-h-11 items-center gap-2 self-end text-sm">
          <input
            type="checkbox"
            className="size-5"
            checked={active}
            onChange={(e) => setActive(e.target.checked)}
          />
          {t('places.shown')}
        </label>
      </div>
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

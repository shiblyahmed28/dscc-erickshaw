import { Search } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { isApiError } from '@/shared/api/errors'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useFindPlace, useLocate } from '../api/mapApi'
import type { Located } from '../types'

interface Props {
  onFound: (l: Located) => void
  /** An area or ward was found: fly there. */
  onPlace?: (p: { lat: number; lon: number }) => void
}

/** Area, ward (name or number) or plate (Bangla or English): fly to the place or to the
 * vehicle's garage and open it. */
export function MapSearch({ onFound, onPlace }: Props) {
  const { t } = useTranslation('map')
  const lang = useLang()
  const place = useFindPlace()
  const [plate, setPlate] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const locate = useLocate()
  const submit = (e: FormEvent) => {
    e.preventDefault()
    setMessage(null)
    const term = plate.trim()
    if (term.length < 2 && !/^[0-9০-৯]$/.test(term)) return
    place
      .mutateAsync(plate.trim())
      .then((p) => {
        if (p === null) return findPlate()
        if (p.lat !== null && p.lon !== null) {
          onPlace?.({ lat: p.lat, lon: p.lon })
          setMessage(t('search.areaFound', { name: p.name, ward: formatNumber(p.ward, lang) }))
        } else {
          setMessage(t('search.areaNoPosition', { name: p.name, ward: formatNumber(p.ward, lang) }))
        }
      })
      .catch(() => setMessage(t('search.error')))
  }
  const findPlate = () => {
    if (plate.trim().length < 2) return setMessage(t('search.notFound'))
    locate
      .mutateAsync(plate.trim())
      .then((found) => {
        if (found.garage) onFound(found)
        else setMessage(t('search.noGarage', { zone: formatZone(found.zone.code, lang) }))
      })
      .catch((err: unknown) =>
        setMessage(
          isApiError(err) && err.status === 404 ? t('search.notFound') : t('search.error'),
        ),
      )
  }
  return (
    <form
      role="search"
      aria-label={t('search.title')}
      onSubmit={submit}
      className="grid gap-1 rounded-xl border border-line bg-surface p-2 shadow-lg"
    >
      <div className="flex gap-1">
        <input
          value={plate}
          onChange={(e) => setPlate(e.target.value)}
          aria-label={t('search.label')}
          placeholder={t('search.placeholder')}
          autoComplete="off"
          className="min-h-11 w-44 rounded-md border border-line bg-surface px-2 text-sm text-ink"
        />
        <Button
          type="submit"
          className="min-h-11"
          disabled={locate.isPending || place.isPending}
          aria-label={t('search.go')}
        >
          <Search aria-hidden className="size-4" />
        </Button>
      </div>
      {message ? (
        <p role="status" className="m-0 max-w-[230px] text-xs text-muted">
          {message}
        </p>
      ) : null}
    </form>
  )
}

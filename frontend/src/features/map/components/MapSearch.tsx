import { Search } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { isApiError } from '@/shared/api/errors'
import { Button } from '@/shared/components/ui/button'
import { useLocate } from '../api/mapApi'
import type { Located } from '../types'

/** Plate (Bangla or English) → fly to its garage and open it. */
export function MapSearch({ onFound }: { onFound: (l: Located) => void }) {
  const { t } = useTranslation('map')
  const [plate, setPlate] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const locate = useLocate()
  const submit = (e: FormEvent) => {
    e.preventDefault()
    setMessage(null)
    if (plate.trim().length < 2) return
    locate
      .mutateAsync(plate.trim())
      .then((found) => {
        if (found.garage) onFound(found)
        else setMessage(t('search.noGarage', { zone: found.zone.code }))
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
          disabled={locate.isPending}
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

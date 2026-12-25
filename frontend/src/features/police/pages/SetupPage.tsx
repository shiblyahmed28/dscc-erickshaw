import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { Place } from '../types'
import {
  useDivisions,
  usePlaces,
  useSavePlace,
  useSaveDivision,
  useSetWard,
  useWardMap,
} from '../api/policeApi'

function Divisions() {
  const { t } = useTranslation('police')
  const lang = useLang()
  const apiError = useApiError()
  const q = useDivisions()
  const save = useSaveDivision()
  const [code, setCode] = useState('')
  const [bn, setBn] = useState('')
  const [en, setEn] = useState('')
  return (
    <section aria-label={t('setup.divisions')} className="grid gap-2">
      <h2 className="m-0 text-base font-semibold">{t('setup.divisions')}</h2>
      {q.isLoading ? <LoadingState /> : null}
      <ul className="m-0 grid list-none gap-2 p-0">
        {(q.data ?? []).map((d) => (
          <li
            key={d.id}
            className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface p-3"
          >
            <strong>{lang === 'bn' ? d.name_bn : d.name_en}</strong>
            <span className="text-sm text-muted">{d.code}</span>
            <span className="text-sm">
              {t('setup.wardCount', { n: formatNumber(d.ward_count, lang) })}
            </span>
            {d.unreviewed_wards > 0 ? (
              <span className="text-sm text-warning">
                {t('setup.unreviewed', { n: formatNumber(d.unreviewed_wards, lang) })}
              </span>
            ) : null}
          </li>
        ))}
      </ul>
      <div className="grid gap-2 sm:grid-cols-4">
        <label className="grid gap-1 text-sm">
          {t('setup.code')}
          <Input
            className="min-h-11"
            dir="ltr"
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
        </label>
        <label className="grid gap-1 text-sm">
          {t('setup.nameBn')}
          <Input className="min-h-11" value={bn} onChange={(e) => setBn(e.target.value)} />
        </label>
        <label className="grid gap-1 text-sm">
          {t('setup.nameEn')}
          <Input className="min-h-11" value={en} onChange={(e) => setEn(e.target.value)} />
        </label>
        <Button
          className="min-h-11 self-end"
          disabled={!code || !bn || !en || save.isPending}
          onClick={() =>
            save.mutate(
              { body: { code, name_bn: bn, name_en: en } },
              {
                onSuccess: () => {
                  setCode('')
                  setBn('')
                  setEn('')
                },
                onError: (e) => toast.error(apiError(e)),
              },
            )
          }
        >
          {t('setup.add')}
        </Button>
      </div>
    </section>
  )
}

function WardMap() {
  const { t } = useTranslation('police')
  const lang = useLang()
  const apiError = useApiError()
  const divisions = useDivisions()
  const map = useWardMap()
  const set = useSetWard()
  return (
    <section aria-label={t('setup.wards')} className="grid gap-2">
      <h2 className="m-0 text-base font-semibold">{t('setup.wards')}</h2>
      <p className="m-0 text-sm text-muted">{t('setup.wardsHelp')}</p>
      {map.isLoading ? <LoadingState /> : null}
      <ul className="m-0 grid list-none gap-1 p-0" data-testid="ward-map">
        {(map.data ?? []).map((w) => (
          <li key={w.ward_id} className="flex flex-wrap items-center gap-2 text-sm">
            <span className="w-16 font-semibold">{formatNumber(w.ward_number, lang)}</span>
            <span className="min-w-32">{lang === 'bn' ? w.ward_name_bn : w.ward_name_en}</span>
            <select
              aria-label={`${w.ward_number}`}
              className="min-h-11 rounded-md border border-input bg-transparent px-2"
              value={w.division ?? ''}
              onChange={(e) =>
                set.mutate(
                  { ward_id: w.ward_id, division: e.target.value, reviewed: true },
                  { onError: (err) => toast.error(apiError(err)) },
                )
              }
            >
              <option value="" disabled>
                {t('setup.chooseDivision')}
              </option>
              {(divisions.data ?? []).map((d) => (
                <option key={d.id} value={d.id}>
                  {lang === 'bn' ? d.name_bn : d.name_en}
                </option>
              ))}
            </select>
            {w.needs_review && w.division ? (
              <>
                <span className="text-xs text-warning">{t('setup.review')}</span>
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() =>
                    set.mutate(
                      { ward_id: w.ward_id, division: w.division as string, reviewed: true },
                      { onError: (err) => toast.error(apiError(err)) },
                    )
                  }
                >
                  {t('setup.confirm')}
                </Button>
              </>
            ) : (
              <span className="text-xs text-muted">{w.division ? t('setup.reviewed') : ''}</span>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

/** One place with the position the police map shows (both numbers, or neither). */
function PlaceRow({ place, name }: { place: Place; name: string }) {
  const { t } = useTranslation('police')
  const apiError = useApiError()
  const save = useSavePlace()
  const [lat, setLat] = useState(place.latitude ?? '')
  const [lon, setLon] = useState(place.longitude ?? '')
  const changed = lat !== (place.latitude ?? '') || lon !== (place.longitude ?? '')
  return (
    <li className="grid gap-2 text-sm sm:grid-cols-[1fr_9rem_9rem_auto] sm:items-center">
      <span>{name}</span>
      <Input
        aria-label={`${name}: ${t('setup.latitude')}`}
        className="min-h-11"
        dir="ltr"
        inputMode="decimal"
        value={lat}
        onChange={(e) => setLat(e.target.value)}
      />
      <Input
        aria-label={`${name}: ${t('setup.longitude')}`}
        className="min-h-11"
        dir="ltr"
        inputMode="decimal"
        value={lon}
        onChange={(e) => setLon(e.target.value)}
      />
      <Button
        variant="outline"
        className="min-h-11"
        disabled={!changed || save.isPending || (lat === '') !== (lon === '')}
        onClick={() =>
          save.mutate(
            {
              id: place.id,
              body: { latitude: lat === '' ? null : lat, longitude: lon === '' ? null : lon },
            },
            {
              onSuccess: () => toast.success(t('setup.positionSaved')),
              onError: (e) => toast.error(apiError(e)),
            },
          )
        }
      >
        {t('setup.savePosition')}
      </Button>
    </li>
  )
}

function Places() {
  const { t } = useTranslation('police')
  const lang = useLang()
  const apiError = useApiError()
  const divisions = useDivisions()
  const places = usePlaces()
  const save = useSavePlace()
  const [division, setDivision] = useState('')
  const [bn, setBn] = useState('')
  const [en, setEn] = useState('')
  return (
    <section aria-label={t('setup.places')} className="grid gap-2">
      <h2 className="m-0 text-base font-semibold">{t('setup.places')}</h2>
      <ul className="m-0 grid list-none gap-2 p-0">
        {(places.data ?? []).map((p) => (
          <PlaceRow key={p.id} place={p} name={lang === 'bn' ? p.name_bn : p.name_en} />
        ))}
      </ul>
      <div className="grid gap-2 sm:grid-cols-4">
        <select
          aria-label={t('setup.divisions')}
          className="min-h-11 rounded-md border border-input bg-transparent px-2"
          value={division}
          onChange={(e) => setDivision(e.target.value)}
        >
          <option value="">{t('setup.chooseDivision')}</option>
          {(divisions.data ?? []).map((d) => (
            <option key={d.id} value={d.id}>
              {lang === 'bn' ? d.name_bn : d.name_en}
            </option>
          ))}
        </select>
        <Input
          aria-label={t('setup.nameBn')}
          className="min-h-11"
          value={bn}
          onChange={(e) => setBn(e.target.value)}
        />
        <Input
          aria-label={t('setup.nameEn')}
          className="min-h-11"
          value={en}
          onChange={(e) => setEn(e.target.value)}
        />
        <Button
          className="min-h-11"
          disabled={!division || !bn || !en || save.isPending}
          onClick={() =>
            save.mutate(
              { body: { division, name_bn: bn, name_en: en } },
              {
                onSuccess: () => {
                  setBn('')
                  setEn('')
                },
                onError: (e) => toast.error(apiError(e)),
              },
            )
          }
        >
          {t('setup.addPlace')}
        </Button>
      </div>
    </section>
  )
}

export default function SetupPage() {
  const { t } = useTranslation('police')
  return (
    <div className="grid gap-6">
      <PageHeader title={t('setup.title')} />
      <Divisions />
      <WardMap />
      <Places />
    </div>
  )
}

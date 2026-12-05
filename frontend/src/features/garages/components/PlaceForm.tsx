import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useWards, useWardsGeoJson } from '@/features/geo/api/geoApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { AddressFields } from '@/features/geo/address/AddressFields'
import { EMPTY_ADDRESS, type AddressValue } from '@/features/geo/address/address'
import { PersonPicker } from '@/features/person/components/PersonPicker'
import { Button } from '@/shared/components/ui/button'
import type { GeoCollection } from '@/shared/map/geo'
import { pickLang, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCity } from '@/shared/city/city'
import { GeoJsonLayer } from '@/shared/map/GeoJsonLayer'
import { featureAt } from '@/shared/map/geo'
import { LocationPicker, type LonLat } from '@/shared/map/LocationPicker'
import type { Place, PlaceBody, PlaceKind } from '../types'

interface Props {
  /** Counter wizard: ward outlines come from the wizard lookup; no owner picker (a toggle decides). */
  wardsGeo?: GeoCollection | undefined
  hideOwner?: boolean
  submitLabel?: string
  kind: PlaceKind
  initial?: Place
  submitting: boolean
  error: string | null
  onSubmit: (body: Partial<PlaceBody>) => void
  onCancel: () => void
}

/**
 * Garage / charging point / parking area form. Click the map to place the pin: the ward is
 * detected from the pin (the server decides on save); choosing a different ward needs a reason.
 */
export function PlaceForm({
  kind,
  initial,
  submitting,
  error,
  onSubmit,
  onCancel,
  wardsGeo: suppliedGeo,
  hideOwner,
  submitLabel,
}: Props) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const city = useCity()
  const fetchedGeo = useWardsGeoJson(!suppliedGeo)
  const wardsGeo = suppliedGeo ? { data: suppliedGeo } : fetchedGeo
  const fetchedWards = useWards(!suppliedGeo)
  const wardList = suppliedGeo
    ? suppliedGeo.features.map((f) => ({
        id: String(f.id),
        number: Number(f.properties.number),
        name_bn: String(f.properties.name_bn ?? ''),
        name_en: String(f.properties.name_en ?? ''),
      }))
    : (fetchedWards.data ?? [])
  const [name, setName] = useState({ bn: initial?.name_bn ?? '', en: initial?.name_en ?? '' })
  const [pin, setPin] = useState<LonLat | null>(
    initial ? { lon: initial.lon, lat: initial.lat } : null,
  )
  const [override, setOverride] = useState(false)
  const [ward, setWard] = useState('')
  const [reason, setReason] = useState('')
  const [capacity, setCapacity] = useState(String(initial?.capacity ?? 0))
  const [owner, setOwner] = useState<{ id: string | null; name: string }>({
    id: initial?.owner_person ?? null,
    name: initial?.owner_name ?? '',
  })
  const [address, setAddress] = useState<AddressValue>({
    ...EMPTY_ADDRESS,
    area: initial?.area ?? null,
    area_other_text: initial?.area_other_text ?? '',
    address_line: initial?.address_line ?? '',
  })
  const [extra, setExtra] = useState({
    has_charging: initial?.has_charging ?? false,
    uses_solar: initial?.uses_solar ?? false,
    charging_licence_no: initial?.charging_licence_no ?? '',
    charging_licence_valid_to: initial?.charging_licence_valid_to ?? '',
    licence_no: initial?.licence_no ?? '',
    licence_valid_to: initial?.licence_valid_to ?? '',
    operator_name: initial?.operator_name ?? '',
  })
  // X7.3: a garage's licence columns are the mirror of the licence — the officers read them,
  // they do not type them.
  const licenceReadOnly = kind === 'garage'
  const [missing, setMissing] = useState<Set<string>>(new Set())

  const detected = pin ? featureAt(wardsGeo.data, pin.lon, pin.lat) : null
  const detectedNumber = detected ? Number(detected.properties.number) : null
  const req = (k: string) => (missing.has(k) ? t('place.required') : undefined)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const lacking = new Set<string>()
    if (!name.bn.trim()) lacking.add('name_bn')
    if (!name.en.trim()) lacking.add('name_en')
    if (!pin) lacking.add('pin')
    // a reason is needed only when the pin sits in a different ward (or detection is unavailable)
    const reasonNeeded = !wardsGeo.data || detected !== null
    if (override && (!ward || (reasonNeeded && !reason.trim()))) lacking.add('ward')
    setMissing(lacking)
    if (lacking.size > 0 || !pin) return
    const body: Partial<PlaceBody> = {
      name_bn: name.bn.trim(),
      name_en: name.en.trim(),
      capacity: Number(capacity) || 0,
    }
    // an edit sends the pin only when it moved, so a ward chosen by hand stays (X1.2)
    if (!initial || pin.lon !== initial.lon || pin.lat !== initial.lat) {
      body.lon = pin.lon
      body.lat = pin.lat
    }
    if (override) {
      body.ward = ward
      body.ward_override_reason = reason.trim()
    }
    if (kind === 'garage') {
      if (!hideOwner) body.owner_person = owner.id
      body.area = address.area
      body.area_other_text = address.area_other_text
      body.address_line = address.address_line
      body.has_charging = extra.has_charging
      body.uses_solar = extra.uses_solar
      // X7.3: the licence columns are not sent — the server owns them (they are the mirror of
      // the licence)
    } else {
      body.licence_no = extra.licence_no
      body.licence_valid_to = extra.licence_valid_to || null
      body.operator_name = extra.operator_name
    }
    onSubmit(body)
  }

  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
        <TextField
          label={t('place.nameBn')}
          value={name.bn}
          onChange={(e) => setName({ ...name, bn: e.target.value })}
          error={req('name_bn')}
        />
        <TextField
          label={t('place.nameEn')}
          value={name.en}
          onChange={(e) => setName({ ...name, en: e.target.value })}
          error={req('name_en')}
        />
        <TextField
          label={t('place.capacity')}
          type="number"
          min={0}
          value={capacity}
          onChange={(e) => setCapacity(e.target.value)}
        />
      </fieldset>

      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <p className="m-0 text-sm text-muted">{t('place.pick')}</p>
        <LocationPicker value={pin} onChange={setPin} label={t('place.pick')}>
          {wardsGeo.data ? <GeoJsonLayer kind="wards" data={wardsGeo.data} /> : null}
        </LocationPicker>
        {missing.has('pin') ? (
          <p role="alert" className="m-0 text-[12.5px] text-bad">
            {t('place.pick')}
          </p>
        ) : null}
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={t('place.lon')}
            type="number"
            step="any"
            value={pin?.lon ?? ''}
            onChange={(e) => setPin({ lon: Number(e.target.value), lat: pin?.lat ?? city.map.lat })}
            dir="ltr"
          />
          <TextField
            label={t('place.lat')}
            type="number"
            step="any"
            value={pin?.lat ?? ''}
            onChange={(e) => setPin({ lon: pin?.lon ?? city.map.lng, lat: Number(e.target.value) })}
            dir="ltr"
          />
        </div>
        {pin ? (
          <p className="m-0 text-sm" data-testid="ward-note">
            {detectedNumber !== null
              ? t('place.wardDetected', { n: formatNumber(detectedNumber, lang) })
              : t('place.wardNone')}
          </p>
        ) : null}
        {pin ? (
          <label className="flex min-h-11 items-center gap-2">
            <input
              type="checkbox"
              checked={override}
              onChange={(e) => setOverride(e.target.checked)}
            />
            {t('place.wardOverride')}
          </label>
        ) : null}
        {override ? (
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t('place.ward')} error={req('ward')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={ward}
                  onChange={(e) => setWard(e.target.value)}
                >
                  <option value="">—</option>
                  {wardList.map((w) => (
                    <option key={w.id} value={w.id}>
                      {formatNumber(w.number, lang)} ·{' '}
                      {pickLang(w as unknown as Record<string, unknown>, 'name', lang)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <TextField
              label={t('place.overrideReason')}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </div>
        ) : null}
      </fieldset>

      {kind === 'garage' ? (
        <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
          <AddressFields
            legend={t('place.address')}
            value={address}
            onChange={setAddress}
            hideWard
          />
          <label className="flex min-h-11 items-center gap-2">
            <input
              type="checkbox"
              checked={extra.has_charging}
              onChange={(e) => setExtra({ ...extra, has_charging: e.target.checked })}
            />
            {t('place.hasCharging')}
          </label>
          <label className="flex min-h-11 items-center gap-2">
            <input
              type="checkbox"
              checked={extra.uses_solar}
              onChange={(e) => setExtra({ ...extra, uses_solar: e.target.checked })}
            />
            {t('place.usesSolar')}
          </label>
          {/* X7.3: the licence's number and last day — the officers read them (the licence
              number is what stands where the old approval number would have been); the
              charging point's own licence is shown beside it. */}
          <TextField
            label={t('place.licence')}
            value={extra.licence_no}
            readOnly
            onChange={(e) => setExtra({ ...extra, licence_no: e.target.value })}
          />
          <TextField
            label={t('place.licenceTo')}
            type="date"
            value={extra.licence_valid_to}
            readOnly
            onChange={(e) => setExtra({ ...extra, licence_valid_to: e.target.value })}
          />
          <TextField
            label={t('place.chargingLicence')}
            value={extra.charging_licence_no}
            readOnly={licenceReadOnly}
            onChange={(e) => setExtra({ ...extra, charging_licence_no: e.target.value })}
          />
          <TextField
            label={t('place.chargingLicenceTo')}
            type="date"
            value={extra.charging_licence_valid_to}
            readOnly={licenceReadOnly}
            onChange={(e) => setExtra({ ...extra, charging_licence_valid_to: e.target.value })}
          />
          <div className={hideOwner ? 'hidden' : 'grid gap-2 sm:col-span-2'}>
            <strong className="text-sm">{t('place.owner')}</strong>
            {owner.id ? (
              <p className="m-0 flex items-center gap-2">
                {owner.name || owner.id}
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setOwner({ id: null, name: '' })}
                >
                  {t('place.ownerNone')}
                </Button>
              </p>
            ) : (
              <PersonPicker
                label={t('form.ownerSearch')}
                kind="persons"
                emptyText={t('form.ownerNone')}
                onPick={(p) =>
                  setOwner({
                    id: p.id,
                    name: pickLang(p as unknown as Record<string, unknown>, 'name', lang),
                  })
                }
              />
            )}
          </div>
        </fieldset>
      ) : (
        <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
          <TextField
            label={t('place.licence')}
            value={extra.licence_no}
            onChange={(e) => setExtra({ ...extra, licence_no: e.target.value })}
          />
          <TextField
            label={t('place.licenceTo')}
            type="date"
            value={extra.licence_valid_to}
            onChange={(e) => setExtra({ ...extra, licence_valid_to: e.target.value })}
          />
          <TextField
            label={t('place.operator')}
            value={extra.operator_name}
            onChange={(e) => setExtra({ ...extra, operator_name: e.target.value })}
          />
        </fieldset>
      )}

      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      <div className="flex gap-2">
        <Button type="submit" disabled={submitting}>
          {submitting ? t('place.saving') : (submitLabel ?? t('place.save'))}
        </Button>
        <Button type="button" variant="outline" onClick={onCancel}>
          {t('place.cancel')}
        </Button>
      </div>
    </form>
  )
}

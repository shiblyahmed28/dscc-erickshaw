import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { toast } from 'sonner'
import { Field, TextField, selectClass } from '@/features/iam/components/fields'
import { newRequestId } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  INJURIES,
  type Injury,
  PERSON_ROLES,
  type PersonRole,
  useAccidentOptions,
  useAccidentSearch,
  useRecordAccident,
  useVehicleInfo,
  type VehicleInfo,
} from '../api/accidentApi'
import type { SubjectHit } from '../api/enforcementApi'

interface VehicleRow {
  key: string
  info: VehicleInfo | null
  description: string
  driver: string
}

interface PersonRow {
  key: string
  person_id: string | null
  driver_profile_id: string | null
  name: string
  mobile: string
  role: PersonRole
  injury: Injury
}

/** Today, as a `date` value in the officer's own clock. */
function localToday(): string {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
}

/** Find a registered vehicle or a person (by NID, in the request body) to add to the accident. */
function Finder({
  onVehicle,
  onPerson,
}: {
  onVehicle: (hit: SubjectHit) => void
  onPerson: (hit: SubjectHit) => void
}) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const [q, setQ] = useState('')
  const [byNid, setByNid] = useState(false)
  const search = useAccidentSearch()
  // not a nested <form>: this sits inside the accident form
  const find = () => {
    if (q.trim()) search.mutate({ q, byNid }, { onError: (error) => toast.error(apiError(error)) })
  }
  const hits = (search.data?.results ?? []).filter((h) =>
    ['VEHICLE', 'OWNER', 'DRIVER'].includes(h.subject_type),
  )
  return (
    <div className="grid gap-2">
      <div className="flex flex-wrap items-end gap-3">
        <TextField
          className="min-w-56 flex-1"
          label={byNid ? t('enforcement.file.nid') : t('enforcement.accident.search')}
          value={q}
          autoComplete="off"
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              find()
            }
          }}
        />
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="h-5 w-5"
            checked={byNid}
            onChange={(e) => {
              setByNid(e.target.checked)
              search.reset()
            }}
          />
          {t('enforcement.file.byNid')}
        </label>
        <Button type="button" variant="outline" className="min-h-11" onClick={find}>
          {t('enforcement.file.find')}
        </Button>
      </div>
      {search.data ? (
        hits.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('enforcement.file.nothing')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('enforcement.file.results')}>
            {hits.map((hit) => (
              <li key={`${hit.subject_type}-${hit.subject_id}`}>
                <Button
                  type="button"
                  variant="outline"
                  className="h-auto min-h-11 w-full justify-start gap-3 text-start"
                  onClick={() => {
                    if (hit.subject_type === 'VEHICLE') onVehicle(hit)
                    else onPerson(hit)
                    search.reset()
                    setQ('')
                  }}
                >
                  <span className="text-xs text-muted">
                    {t(`enforcement.subjects.${hit.subject_type}`)}
                  </span>
                  <strong>{hit.label[lang]}</strong>
                  <span className="text-xs text-muted">{hit.detail}</span>
                </Button>
              </li>
            ))}
          </ul>
        )
      ) : null}
    </div>
  )
}

/** Record an accident (X4.2): the vehicles and people in it, where and when, and photos. */
export default function AccidentFormPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const options = useAccidentOptions()
  const vehicleInfo = useVehicleInfo()
  const record = useRecordAccident()
  const [key] = useState(newRequestId)
  const [vehicles, setVehicles] = useState<VehicleRow[]>([])
  const [people, setPeople] = useState<PersonRow[]>([])
  const [other, setOther] = useState('')
  // drivers found by number: they can be named as the driver of any vehicle below
  const [found, setFound] = useState<{ id: string; label: string }[]>([])
  const [form, setForm] = useState({
    accident_date: localToday(),
    accident_time: '',
    location_bn: '',
    location_en: '',
    police_station: '',
    description_bn: '',
    ward: '',
    division: '',
  })
  const [files, setFiles] = useState<{ id: string; name: string }[]>([])
  const [uploadKey, setUploadKey] = useState(0)

  if (options.isLoading) return <LoadingState />
  if (options.isError || !options.data)
    return <ErrorState message={apiError(options.error)} onRetry={() => void options.refetch()} />
  const { divisions, wards } = options.data
  const division = form.division || (divisions.length === 1 ? divisions[0]!.id : '')
  const set = (name: keyof typeof form, value: string) => setForm((f) => ({ ...f, [name]: value }))
  const failed = (error: unknown) => toast.error(apiError(error))

  const addVehicle = (hit: SubjectHit) => {
    if (vehicles.some((v) => v.info?.vehicle_id === hit.subject_id)) return
    vehicleInfo.mutate(
      { vehicleId: hit.subject_id, on: form.accident_date },
      {
        onSuccess: (info) =>
          setVehicles((rows) => [
            ...rows,
            { key: info.vehicle_id, info, description: '', driver: '' },
          ]),
        onError: failed,
      },
    )
  }
  const addPerson = (person: Partial<PersonRow>) =>
    setPeople((rows) => [
      ...rows,
      {
        key: newRequestId(),
        person_id: null,
        driver_profile_id: null,
        name: '',
        mobile: '',
        role: 'PEDESTRIAN',
        injury: 'NONE',
        ...person,
      },
    ])
  const patchPerson = (rowKey: string, patch: Partial<PersonRow>) =>
    setPeople((rows) => rows.map((r) => (r.key === rowKey ? { ...r, ...patch } : r)))

  const pickWard = (id: string) => {
    set('ward', id)
    const mapped = wards.find((w) => w.id === id)?.division_id
    if (mapped && divisions.some((d) => d.id === mapped)) set('division', mapped)
  }
  const involved = vehicles.length > 0 || people.length > 0
  const registered = (p: PersonRow) => p.person_id !== null || p.driver_profile_id !== null
  const named = people.every((p) => registered(p) || p.name.trim() !== '')
  const ready =
    involved && named && form.location_bn.trim() !== '' && division !== '' && !record.isPending

  const submit = (e: FormEvent) => {
    e.preventDefault()
    record.mutate(
      {
        key,
        body: {
          police_division_id: division,
          accident_date: form.accident_date,
          accident_time: form.accident_time || null,
          location_bn: form.location_bn,
          location_en: form.location_en || form.location_bn,
          description_bn: form.description_bn,
          description_en: '',
          police_station: form.police_station,
          ward_id: form.ward || null,
          vehicles: vehicles.map((v) => ({
            vehicle_id: v.info?.vehicle_id ?? null,
            driver_profile_id: v.driver || null,
            description: v.description,
          })),
          people: people.map((p) => ({
            person_id: p.person_id,
            driver_profile_id: p.driver_profile_id,
            name: p.name,
            mobile: p.mobile,
            role: p.role,
            injury: p.injury,
            note: '',
          })),
          file_ids: files.map((f) => f.id),
        },
      },
      {
        onSuccess: (accident) => {
          toast.success(t('enforcement.accident.recorded'))
          void navigate(`/enforcement/accidents/${accident.id}`)
        },
        onError: failed,
      },
    )
  }

  return (
    <form onSubmit={submit} className="grid max-w-3xl gap-4">
      <PageHeader title={t('enforcement.accident.record')} />

      <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <h3 className="m-0 text-base font-semibold">{t('enforcement.accident.involved')}</h3>
        <Finder
          onVehicle={addVehicle}
          onPerson={(hit) => {
            if (hit.subject_type === 'DRIVER')
              setFound((now) => [
                ...now.filter((d) => d.id !== hit.subject_id),
                { id: hit.subject_id, label: `${hit.label[lang]} · ${hit.detail}` },
              ])
            addPerson({
              person_id: hit.subject_type === 'OWNER' ? hit.subject_id : null,
              driver_profile_id: hit.subject_type === 'DRIVER' ? hit.subject_id : null,
              name: hit.label[lang],
              role: hit.subject_type === 'DRIVER' ? 'DRIVER' : 'OTHER',
            })
          }}
        />
        <ul
          className="m-0 grid list-none gap-2 p-0"
          aria-label={t('enforcement.accident.vehicles')}
        >
          {vehicles.map((v) => (
            <li key={v.key} className="grid gap-2 rounded-xl border border-line p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong>{v.info ? v.info.label[lang] : v.description}</strong>
                <Button
                  type="button"
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setVehicles((rows) => rows.filter((r) => r.key !== v.key))}
                >
                  {t('enforcement.file.removePhoto')}
                </Button>
              </div>
              {v.info?.owner ? (
                <p className="m-0 text-sm">
                  {t('enforcement.accident.owner')}:{' '}
                  {(lang === 'bn' ? v.info.owner.name_bn : v.info.owner.name_en) ||
                    v.info.owner.name_bn}{' '}
                  · {v.info.owner.nid} · {v.info.owner.mobile}
                </p>
              ) : null}
              {v.info ? (
                <Field label={t('enforcement.file.driver')}>
                  {(id) => (
                    <select
                      id={id}
                      className={selectClass}
                      value={v.driver}
                      onChange={(e) =>
                        setVehicles((rows) =>
                          rows.map((r) => (r.key === v.key ? { ...r, driver: e.target.value } : r)),
                        )
                      }
                    >
                      <option value="">{t('enforcement.file.noDriver')}</option>
                      {found
                        .filter((f) => !v.info!.drivers.some((d) => d.driver_profile_id === f.id))
                        .map((f) => (
                          <option key={f.id} value={f.id}>
                            {f.label}
                          </option>
                        ))}
                      {v.info!.drivers.map((d) => (
                        <option key={d.driver_profile_id} value={d.driver_profile_id}>
                          {(lang === 'bn' ? d.name_bn : d.name_en || d.name_bn) +
                            ' · ' +
                            d.driver_no}
                        </option>
                      ))}
                    </select>
                  )}
                </Field>
              ) : null}
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap items-end gap-3">
          <TextField
            className="min-w-56 flex-1"
            label={t('enforcement.accident.otherVehicle')}
            value={other}
            maxLength={150}
            onChange={(e) => setOther(e.target.value)}
          />
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            disabled={!other.trim()}
            onClick={() => {
              setVehicles((rows) => [
                ...rows,
                { key: newRequestId(), info: null, description: other.trim(), driver: '' },
              ])
              setOther('')
            }}
          >
            {t('enforcement.accident.addVehicle')}
          </Button>
        </div>

        <h4 className="m-0 text-sm font-semibold">{t('enforcement.accident.people')}</h4>
        {people.map((p, i) => (
          <fieldset
            key={p.key}
            className="m-0 grid gap-3 rounded-xl border border-line p-3 sm:grid-cols-2"
          >
            <legend className="px-1 text-xs text-muted">
              {t('enforcement.accident.person', { n: formatNumber(i + 1, lang) })}
            </legend>
            <TextField
              label={t('enforcement.accident.name')}
              value={p.name}
              maxLength={150}
              disabled={registered(p)}
              onChange={(e) => patchPerson(p.key, { name: e.target.value })}
            />
            <TextField
              label={t('enforcement.file.mobile')}
              value={p.mobile}
              maxLength={20}
              inputMode="tel"
              disabled={registered(p)}
              onChange={(e) => patchPerson(p.key, { mobile: e.target.value })}
            />
            <Field label={t('enforcement.accident.role')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={p.role}
                  onChange={(e) => patchPerson(p.key, { role: e.target.value as PersonRole })}
                >
                  {PERSON_ROLES.map((role) => (
                    <option key={role} value={role}>
                      {t(`enforcement.accident.roles.${role}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={t('enforcement.accident.injury')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={p.injury}
                  onChange={(e) => patchPerson(p.key, { injury: e.target.value as Injury })}
                >
                  {INJURIES.map((injury) => (
                    <option key={injury} value={injury}>
                      {t(`enforcement.accident.injuries.${injury}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Button
              type="button"
              variant="outline"
              className="min-h-11 justify-self-start"
              onClick={() => setPeople((rows) => rows.filter((r) => r.key !== p.key))}
            >
              {t('enforcement.file.removePhoto')}
            </Button>
          </fieldset>
        ))}
        <Button
          type="button"
          variant="outline"
          className="min-h-11 justify-self-start"
          onClick={() => addPerson({})}
        >
          {t('enforcement.accident.addPerson')}
        </Button>
      </section>

      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label={t('enforcement.accident.date')}
          type="date"
          value={form.accident_date}
          max={localToday()}
          required
          onChange={(e) => set('accident_date', e.target.value)}
        />
        <TextField
          label={t('enforcement.accident.time')}
          type="time"
          value={form.accident_time}
          onChange={(e) => set('accident_time', e.target.value)}
        />
        <TextField
          label={t('enforcement.accident.placeBn')}
          value={form.location_bn}
          maxLength={200}
          required
          onChange={(e) => set('location_bn', e.target.value)}
        />
        <TextField
          label={t('enforcement.accident.placeEn')}
          value={form.location_en}
          maxLength={200}
          onChange={(e) => set('location_en', e.target.value)}
        />
        <Field label={t('enforcement.ward')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={form.ward}
              onChange={(e) => pickWard(e.target.value)}
            >
              <option value="">{t('enforcement.file.choose')}</option>
              {wards.map((w) => (
                <option key={w.id} value={w.id}>
                  {formatNumber(w.number, lang)} · {lang === 'bn' ? w.name_bn : w.name_en}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('enforcement.file.division')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={division}
              required
              onChange={(e) => set('division', e.target.value)}
            >
              <option value="">{t('enforcement.file.choose')}</option>
              {divisions.map((d) => (
                <option key={d.id} value={d.id}>
                  {lang === 'bn' ? d.name_bn : d.name_en}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('enforcement.accident.station')}
          value={form.police_station}
          maxLength={150}
          onChange={(e) => set('police_station', e.target.value)}
        />
      </div>
      <Field label={t('enforcement.accident.description')}>
        {(id) => (
          <textarea
            id={id}
            className={`${selectClass} min-h-24 py-2`}
            maxLength={500}
            value={form.description_bn}
            onChange={(e) => set('description_bn', e.target.value)}
          />
        )}
      </Field>

      <section className="grid gap-2" aria-labelledby="accident-new-photos">
        <h3 id="accident-new-photos" className="m-0 text-sm font-semibold">
          {t('enforcement.file.photos')}
        </h3>
        {files.length > 0 ? (
          <ul className="m-0 grid list-none gap-1 p-0 text-sm">
            {files.map((f) => (
              <li key={f.id}>{f.name}</li>
            ))}
          </ul>
        ) : null}
        <FileUpload
          key={uploadKey}
          purpose="EVIDENCE"
          onUploaded={(uploaded) => {
            setFiles((now) => [...now, { id: uploaded.id, name: uploaded.original_name }])
            setUploadKey((k) => k + 1)
          }}
        />
      </section>

      {!involved ? (
        <p className="m-0 text-sm text-muted">{t('enforcement.accident.needOne')}</p>
      ) : null}
      <Button type="submit" className="min-h-12" disabled={!ready}>
        {t('enforcement.accident.save')}
      </Button>
    </form>
  )
}

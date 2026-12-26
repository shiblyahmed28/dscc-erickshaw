import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { toast } from 'sonner'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useSaveLicenceSection } from '@/features/licenceApps/api/licenceAppApi'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { LocationPicker } from '@/shared/map/LocationPicker'
import { useGarageOptions } from '../api/garageApi'
import {
  asText,
  CHARGING_FIELDS,
  checkNames,
  filled,
  GARAGE_FIELDS,
  type FieldDef,
  PREMISES_FIELDS,
  REQUEST_FIELDS,
  SAFETY_FIELDS,
  type SectionName,
  type Values,
} from '../fields'

type Sections = Record<string, Record<string, unknown>>
type OnDirty = (name: SectionName, dirty: boolean) => void

/** The label of a field the server named, for example `premises.lat`. */
function useGarageFieldLabel() {
  const { t } = useTranslation('garage')
  return (path: string) => {
    const field = path.split('.').at(-1) ?? ''
    return t(`application.field.${field}`, { defaultValue: field })
  }
}

/** One section card: its fields, a Save button and the names of the fields the server refused. */
function SectionCard({
  applicationId,
  name,
  values,
  saved,
  onDirty,
  children,
}: {
  applicationId: string
  name: SectionName
  values: () => Record<string, unknown>
  saved: boolean
  onDirty: OnDirty
  children: ReactNode
}) {
  const { t } = useTranslation('garage')
  const apiError = useApiError()
  const save = useSaveLicenceSection(applicationId)
  const [wrong, setWrong] = useState<string[]>([])
  const label = useGarageFieldLabel()
  const current = JSON.stringify(values())
  const [stored, setStored] = useState(current)
  const dirty = current !== stored
  // an edit that is not saved would be left behind by the submit
  useEffect(() => onDirty(name, dirty), [onDirty, name, dirty])
  return (
    <form
      noValidate
      aria-label={t(`application.section.${name}`)}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e: FormEvent) => {
        e.preventDefault()
        setWrong([])
        const sent = values()
        save.mutate(
          { name, values: sent },
          {
            onSuccess: () => {
              setStored(JSON.stringify(sent))
              toast.success(t('application.saved'))
            },
            onError: (err) => {
              const fields = isApiError(err) ? err.data?.fields : undefined
              if (Array.isArray(fields)) setWrong(fields.map(String))
              toast.error(apiError(err))
            },
          },
        )
      }}
    >
      <h2 className="m-0 text-base font-semibold">
        {t(`application.section.${name}`)}
        {dirty ? (
          <span className="ml-2 text-xs text-warn">{t('application.unsaved')}</span>
        ) : saved ? (
          <span className="ml-2 text-xs text-muted">{t('application.sectionSaved')}</span>
        ) : null}
      </h2>
      {children}
      {wrong.length > 0 ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {wrong.includes('premises.lat') && wrong.includes('premises.lon')
            ? t('application.outsideCity') // both at once: a pin no ward of the city holds
            : `${t('application.check')}: ${wrong.map(label).join(', ')}`}
        </p>
      ) : null}
      <Button type="submit" className="min-h-11 justify-self-start" disabled={save.isPending}>
        {t('application.save')}
      </Button>
    </form>
  )
}

function Inputs({
  fields,
  values,
  set,
  choices,
}: {
  fields: FieldDef[]
  values: Values
  set: (name: string, value: string) => void
  choices: Record<string, string[]>
}) {
  const { t } = useTranslation('garage')
  return (
    <>
      {fields.map((f) => {
        const label = t(`application.field.${f.name}`)
        const optional = f.optional || (f.requiredWith && values[f.requiredWith] !== 'true')
        if (f.kind === 'check') {
          return (
            <label key={f.name} className="flex min-h-11 items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-5"
                checked={values[f.name] === 'true'}
                onChange={(e) => set(f.name, e.target.checked ? 'true' : 'false')}
              />
              {label}
            </label>
          )
        }
        if (f.kind === 'select') {
          const options = choices[f.name] ?? []
          return (
            <Field key={f.name} label={label}>
              {(id, describedBy) => (
                <select
                  id={id}
                  aria-describedby={describedBy}
                  className={selectClass}
                  value={values[f.name] ?? ''}
                  onChange={(e) => set(f.name, e.target.value)}
                >
                  <option value="">{t('application.choose')}</option>
                  {options.map((o) => (
                    <option key={o} value={o}>
                      {t(`options.${o}`, { defaultValue: o })}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          )
        }
        return (
          <Field
            key={f.name}
            label={optional ? `${label} (${t('application.optional')})` : label}
            className={f.kind === 'long' ? 'sm:col-span-2' : ''}
          >
            {(id, describedBy) => (
              <Input
                id={id}
                aria-describedby={describedBy}
                className="min-h-11"
                type={f.kind === 'decimal' ? 'number' : f.kind === 'number' ? 'number' : f.kind}
                step={f.kind === 'decimal' ? '0.01' : undefined}
                min={f.kind === 'number' || f.kind === 'decimal' ? 0 : undefined}
                value={values[f.name] ?? ''}
                onChange={(e) => set(f.name, e.target.value)}
              />
            )}
          </Field>
        )
      })}
    </>
  )
}

function Section({
  applicationId,
  name,
  section,
  fields,
  onDirty,
  choices,
  checks,
}: {
  applicationId: string
  name: SectionName
  section?: object
  fields: FieldDef[]
  onDirty: OnDirty
  choices: Record<string, string[]>
  checks: string[]
}) {
  const [values, setValues] = useState(() => asText(section as Record<string, unknown>))
  const set = (field: string, value: string) => setValues((v) => ({ ...v, [field]: value }))
  return (
    <SectionCard
      applicationId={applicationId}
      name={name}
      onDirty={onDirty}
      saved={Boolean(section)}
      values={() => filled(values, checks)}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Inputs fields={fields} values={values} set={set} choices={choices} />
      </div>
    </SectionCard>
  )
}

const PIN_FIELDS = new Set(['lat', 'lon'])
/** The premises, with the pin on a map: nobody knows the latitude of their own garage, and the
 * two numbers were all the form asked for (B-150). The number fields stay the keyboard path. The
 * server finds the ward of the pin: the form neither sends one (a moved pin kept the old ward) nor
 * asks for a reason to change it. */
function Premises({
  applicationId,
  section,
  onDirty,
}: {
  applicationId: string
  section?: object
  onDirty: OnDirty
}) {
  const { t } = useTranslation('garage')
  const lang = useLang()
  const stored = asText(section as Record<string, unknown>)
  const [values, setValues] = useState(() =>
    Object.fromEntries(Object.entries(stored).filter(([k]) => !k.startsWith('ward_'))),
  )
  const set = (field: string, value: string) => setValues((v) => ({ ...v, [field]: value }))
  const pin = values.lat && values.lon ? { lat: Number(values.lat), lon: Number(values.lon) } : null
  const inputs = (fields: FieldDef[]) => (
    <div className="grid gap-3 sm:grid-cols-2">
      <Inputs fields={fields} values={values} set={set} choices={{}} />
    </div>
  )
  const place = PREMISES_FIELDS.filter((f) => PIN_FIELDS.has(f.name))
  const rest = PREMISES_FIELDS.filter(
    (f) => !PIN_FIELDS.has(f.name) && f.name !== 'ward_override_reason',
  )
  const here = values.lat === stored.lat && values.lon === stored.lon
  const ward = here ? stored[lang === 'bn' ? 'ward_name_bn' : 'ward_name_en'] : ''
  return (
    <SectionCard
      applicationId={applicationId}
      name="premises"
      onDirty={onDirty}
      saved={Boolean(section)}
      values={() => filled(values)}
    >
      {inputs(rest)}
      <p className="m-0 text-sm text-muted">{t('application.pickPlace')}</p>
      <LocationPicker
        label={t('application.pickPlace')}
        value={pin}
        onChange={(p) => {
          set('lat', String(p.lat))
          set('lon', String(p.lon))
        }}
      />
      {inputs(place)}
      {ward ? (
        <p className="m-0 text-sm">
          {t('application.wardOfPin')}: {ward}
        </p>
      ) : null}
    </SectionCard>
  )
}

/** The request section: the two ticks and how the applicant holds the premises. The ticks
 * decide which sections the rest of the form asks for, so they are kept here and passed
 * down. */
function Request({
  applicationId,
  section,
  onDirty,
  choices,
  onTicks,
}: {
  applicationId: string
  section?: object
  onDirty: OnDirty
  choices: Record<string, string[]>
  onTicks: (wantsGarage: boolean, wantsCharging: boolean) => void
}) {
  const [values, setValues] = useState(() => asText(section as Record<string, unknown>))
  const set = (field: string, value: string) => {
    setValues((v) => {
      const next = { ...v, [field]: value }
      onTicks(next.wants_garage === 'true', next.wants_charging === 'true')
      return next
    })
  }
  return (
    <SectionCard
      applicationId={applicationId}
      name="request"
      onDirty={onDirty}
      saved={Boolean(section)}
      values={() => filled(values, checkNames(REQUEST_FIELDS))}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Inputs fields={REQUEST_FIELDS} values={values} set={set} choices={choices} />
      </div>
    </SectionCard>
  )
}

/** The garage and charging point licence application form (X7.1): what the applicant wants, the
 * premises, the garage and the charging facts, and the safety. The charging facts are asked only
 * when the charging point is ticked. Each part is saved on its own; the server checks all of
 * them again at submit. */
export function GarageForm({
  applicationId,
  sections,
  onDirty,
}: {
  applicationId: string
  sections: Sections
  onDirty: OnDirty
}) {
  const { t } = useTranslation('garage')
  const options = useGarageOptions()
  const chargerTypes = options.data?.charger_types ?? []
  const ownershipBases = options.data?.ownership_bases ?? []
  const choices = { ownership: ownershipBases, charger_type: chargerTypes }
  const saved = (sections.request ?? {}) as Record<string, unknown>
  // the ticks decide which sections the form asks for; until the request part is saved, the
  // saved ticks are shown (the parts already stored stay visible)
  const [wants, setWants] = useState({
    garage: Boolean(saved.wants_garage),
    charging: Boolean(saved.wants_charging),
  })
  const onTicks = (garage: boolean, charging: boolean) => setWants({ garage, charging })
  return (
    <div className="grid gap-3">
      <p className="m-0 text-sm text-muted">{t('application.help')}</p>
      <p className="m-0 text-sm text-muted">{t('application.requestHelp')}</p>
      <Request
        applicationId={applicationId}
        onDirty={onDirty}
        choices={choices}
        onTicks={onTicks}
        {...(sections.request ? { section: sections.request } : {})}
      />
      <Premises
        applicationId={applicationId}
        onDirty={onDirty}
        {...(sections.premises ? { section: sections.premises } : {})}
      />
      {wants.garage ? (
        <Section
          applicationId={applicationId}
          name="garage"
          onDirty={onDirty}
          fields={GARAGE_FIELDS}
          choices={choices}
          checks={checkNames(GARAGE_FIELDS)}
          {...(sections.garage ? { section: sections.garage } : {})}
        />
      ) : null}
      {wants.charging ? (
        <Section
          applicationId={applicationId}
          name="charging"
          onDirty={onDirty}
          fields={CHARGING_FIELDS}
          choices={choices}
          checks={checkNames(CHARGING_FIELDS)}
          {...(sections.charging ? { section: sections.charging } : {})}
        />
      ) : null}
      <Section
        applicationId={applicationId}
        name="safety"
        onDirty={onDirty}
        fields={SAFETY_FIELDS}
        choices={choices}
        checks={checkNames(SAFETY_FIELDS)}
        {...(sections.safety ? { section: sections.safety } : {})}
      />
    </div>
  )
}

/** The submitted garage form, read only: the officer's review and the applicant after the
 * submit. */
export function GarageSections({ sections }: { sections: Sections }) {
  const { t } = useTranslation('garage')
  const lang = useLang()
  const wants = (sections.request ?? {}) as Record<string, unknown>
  const rows = (values: Values, fields: FieldDef[]) =>
    fields.map((f): [string, string] => {
      const raw = values[f.name] ?? ''
      let shown = raw
      if (raw && f.kind === 'select') shown = t(`options.${raw}`, { defaultValue: raw })
      // a box that was never touched is not sent: it is a "no", not an open question
      if (f.kind === 'check') shown = raw === 'true' ? t('application.yes') : t('application.no')
      if (raw && (f.kind === 'number' || f.kind === 'decimal') && lang === 'bn')
        shown = toBnDigits(raw)
      return [t(`application.field.${f.name}`), shown]
    })
  /** The ward the server found for the pin, and why another one was taken (an old form). */
  const ward = (values: Values): [string, string][] => [
    [t('application.wardOfPin'), (lang === 'bn' ? values.ward_name_bn : values.ward_name_en) ?? ''],
    ...(values.ward_override_reason
      ? [
          [t('application.field.ward_override_reason'), values.ward_override_reason] as [
            string,
            string,
          ],
        ]
      : []),
  ]
  const block = (name: SectionName, fields: FieldDef[]) => {
    const values = asText(sections[name])
    if (!sections[name]) return null
    return (
      <div key={name} className="grid gap-2">
        <h3 className="m-0 text-sm font-semibold">{t(`application.section.${name}`)}</h3>
        <dl className="m-0 grid gap-2 sm:grid-cols-2">
          {[...rows(values, fields), ...(name === 'premises' ? ward(values) : [])].map(
            ([label, value]) => (
              <div key={label}>
                <dt className="text-xs text-muted">{label}</dt>
                <dd className="m-0 break-words">{value || '—'}</dd>
              </div>
            ),
          )}
        </dl>
      </div>
    )
  }
  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm">
        {t('application.wantsGarage')}:{' '}
        {wants.wants_garage ? t('application.yes') : t('application.no')} ·{' '}
        {t('application.wantsCharging')}:{' '}
        {wants.wants_charging ? t('application.yes') : t('application.no')}
      </p>
      {block('request', REQUEST_FIELDS)}
      {block(
        'premises',
        PREMISES_FIELDS.filter((f) => f.name !== 'ward_override_reason'),
      )}
      {block('garage', GARAGE_FIELDS)}
      {block('charging', CHARGING_FIELDS)}
      {block('safety', SAFETY_FIELDS)}
    </div>
  )
}

import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass } from '@/features/iam/components/fields'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { LocationPicker } from '@/shared/map/LocationPicker'
import { type SectionName, useManufacturerOptions, useSaveSection } from '../api/manufacturingApi'
import {
  asText,
  COMPANY_FIELDS,
  type FieldDef,
  filled,
  MODEL_FIELDS,
  QUOTA_FIELDS,
  type Values,
} from '../fields'
import { useFieldLabel } from '../useFieldLabel'

type Sections = Record<string, Record<string, unknown>>
type OnDirty = (name: SectionName, dirty: boolean) => void
interface Owner {
  name: string
  nid: string
  mobile: string
}
const NO_OWNER: Owner = { name: '', nid: '', mobile: '' }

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
  const { t } = useTranslation('manufacturer')
  const apiError = useApiError()
  const save = useSaveSection(applicationId)
  const [wrong, setWrong] = useState<string[]>([])
  const label = useFieldLabel()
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
          {t('application.check')}: {wrong.map(label).join(', ')}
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
  hints = {},
}: {
  fields: FieldDef[]
  values: Values
  set: (name: string, value: string) => void
  hints?: Record<string, string>
}) {
  const { t } = useTranslation('manufacturer')
  return (
    <>
      {fields.map((f) => {
        const label = t(`application.field.${f.name}`)
        const hint = hints[f.name]
        return (
          <Field
            key={f.name}
            label={f.optional ? `${label} (${t('application.optional')})` : label}
            {...(hint ? { hint } : {})}
            className={f.kind === 'long' ? 'sm:col-span-2' : ''}
          >
            {(id, describedBy) => (
              <Input
                id={id}
                aria-describedby={describedBy}
                className="min-h-11"
                type={f.kind === 'long' ? 'text' : f.kind}
                {...(f.kind === 'number' ? { min: 0, step: 'any' } : {})}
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

function Company({
  applicationId,
  section,
  onDirty,
}: {
  applicationId: string
  section?: object
  onDirty: OnDirty
}) {
  const { t } = useTranslation('manufacturer')
  const [values, setValues] = useState(() => asText(section as Record<string, unknown>))
  const set = (name: string, value: string) => setValues((v) => ({ ...v, [name]: value }))
  const lat = Number(values.factory_lat)
  const lon = Number(values.factory_lon)
  const pin = values.factory_lat && values.factory_lon ? { lat, lon } : null
  return (
    <SectionCard
      applicationId={applicationId}
      name="company"
      onDirty={onDirty}
      saved={Boolean(section)}
      values={() => filled(values)}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Inputs fields={COMPANY_FIELDS} values={values} set={set} />
      </div>
      <p className="m-0 text-sm text-muted">{t('application.pickFactory')}</p>
      <LocationPicker
        label={t('application.pickFactory')}
        value={pin}
        onChange={(p) =>
          setValues((v) => ({ ...v, factory_lat: String(p.lat), factory_lon: String(p.lon) }))
        }
      />
      <div className="grid gap-3 sm:grid-cols-2">
        <Inputs
          fields={[
            { name: 'factory_lat', kind: 'number' },
            { name: 'factory_lon', kind: 'number' },
          ]}
          values={values}
          set={set}
        />
      </div>
    </SectionCard>
  )
}

function Owners({
  applicationId,
  section,
  most,
  onDirty,
}: {
  applicationId: string
  section?: { people?: Owner[] }
  most: number
  onDirty: OnDirty
}) {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const [rows, setRows] = useState<Owner[]>(() =>
    section?.people?.length ? section.people.map((p) => ({ ...NO_OWNER, ...p })) : [NO_OWNER],
  )
  const set = (index: number, patch: Partial<Owner>) =>
    setRows((all) => all.map((r, i) => (i === index ? { ...r, ...patch } : r)))
  return (
    <SectionCard
      applicationId={applicationId}
      name="owners"
      onDirty={onDirty}
      saved={Boolean(section)}
      values={() => ({ people: rows.filter((r) => r.name || r.nid || r.mobile) })}
    >
      {rows.map((row, i) => (
        <fieldset
          key={i}
          className="m-0 grid gap-3 rounded-md border border-line p-3 sm:grid-cols-3"
        >
          <legend className="text-sm">
            {t('application.owner', { n: formatNumber(i + 1, lang) })}
          </legend>
          {(
            [
              ['name', 'person_name', 'text'],
              ['nid', 'nid', 'text'],
              ['mobile', 'mobile', 'tel'],
            ] as const
          ).map(([key, labelKey, type]) => (
            <Field key={key} label={t(`application.field.${labelKey}`)}>
              {(id) => (
                <Input
                  id={id}
                  type={type}
                  className="min-h-11"
                  inputMode={key === 'nid' ? 'numeric' : undefined}
                  autoComplete="off"
                  value={row[key]}
                  onChange={(e) => set(i, { [key]: e.target.value })}
                />
              )}
            </Field>
          ))}
          {rows.length > 1 ? (
            <Button
              type="button"
              variant="outline"
              className="min-h-11 justify-self-start"
              onClick={() => setRows((all) => all.filter((_, x) => x !== i))}
            >
              {t('application.removeOwner')}
            </Button>
          ) : null}
        </fieldset>
      ))}
      <Button
        type="button"
        variant="outline"
        className="min-h-11 justify-self-start"
        disabled={rows.length >= most}
        onClick={() => setRows((all) => [...all, NO_OWNER])}
      >
        {t('application.addOwner')}
      </Button>
    </SectionCard>
  )
}

/** The model part of the form: also a company's own new-model application (X5.3). */
export function ModelPart({
  applicationId,
  section,
  onDirty,
}: {
  applicationId: string
  section?: object
  onDirty: OnDirty
}) {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const apiError = useApiError()
  const options = useManufacturerOptions()
  const [values, setValues] = useState(() => asText(section as Record<string, unknown>))
  const set = (name: string, value: string) => setValues((v) => ({ ...v, [name]: value }))
  if (options.isLoading) return <LoadingState />
  if (options.isError || !options.data)
    return <ErrorState message={apiError(options.error)} onRetry={() => void options.refetch()} />
  const o = options.data
  const most = (value: string) => t('application.most', { n: formatNumber(Number(value), lang) })
  const select = (name: string, choices: { value: string; label: string }[], hint?: string) => (
    <Field label={t(`application.field.${name}`)} {...(hint ? { hint } : {})}>
      {(id, describedBy) => (
        <select
          id={id}
          aria-describedby={describedBy}
          className={selectClass}
          value={values[name] ?? ''}
          onChange={(e) => set(name, e.target.value)}
        >
          <option value="">{t('application.choose')}</option>
          {choices.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
      )}
    </Field>
  )
  const listed = o.speedometers.map((s) => ({
    value: s.id,
    label: `${s.maker} · ${s.model_name} · ${s.buet_approval_no}`,
  }))
  // a speedometer that has since left the list stays visible until another is picked
  const picked = values.speedometer_id
  const kept = (section as { speedometer?: Record<string, string> } | undefined)?.speedometer
  if (picked && kept && !listed.some((s) => s.value === picked))
    listed.push({
      value: picked,
      label: `${kept.maker} · ${kept.model} · ${kept.buet_approval_no} (${t('application.notListed')})`,
    })
  return (
    <SectionCard
      applicationId={applicationId}
      name="model"
      onDirty={onDirty}
      saved={Boolean(section)}
      values={() => filled(values)}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Inputs
          fields={MODEL_FIELDS}
          values={values}
          set={set}
          hints={{
            horn_db: most(o.max_horn_db),
            speed_limiter_kmh: most(o.max_speed_limiter_kmh),
          }}
        />
        {select(
          'seats',
          o.seats.map((n) => ({ value: String(n), label: formatNumber(n, lang) })),
        )}
        {select(
          'battery_type',
          o.battery_types.map((b) => ({ value: b, label: t(`application.battery.${b}`) })),
        )}
        {select('speedometer_id', listed, t('application.speedometerHint'))}
      </div>
    </SectionCard>
  )
}

/** The applicant's manufacturer licence form (X5.1): company, owners or directors, one model.
 * Each part is saved on its own; the server checks all of them again at submit. */
export function ManufacturerForm({
  applicationId,
  sections,
  onDirty,
}: {
  applicationId: string
  sections: Sections
  onDirty: OnDirty
}) {
  const { t } = useTranslation('manufacturer')
  const options = useManufacturerOptions()
  return (
    <div className="grid gap-3">
      <p className="m-0 text-sm text-muted">{t('application.help')}</p>
      <Company
        onDirty={onDirty}
        applicationId={applicationId}
        {...(sections.company ? { section: sections.company } : {})}
      />
      <Owners
        onDirty={onDirty}
        applicationId={applicationId}
        most={options.data?.max_owners ?? 20}
        {...(sections.owners ? { section: sections.owners as { people?: Owner[] } } : {})}
      />
      <ModelPart
        onDirty={onDirty}
        applicationId={applicationId}
        {...(sections.model ? { section: sections.model } : {})}
      />
    </div>
  )
}

/** How many more vehicles of an approved model the company asks for, and why (X5.3). */
export function QuotaPart({
  applicationId,
  section,
  onDirty,
}: {
  applicationId: string
  section?: object
  onDirty: OnDirty
}) {
  const [values, setValues] = useState(() => asText(section as Record<string, unknown>))
  const set = (name: string, value: string) => setValues((v) => ({ ...v, [name]: value }))
  return (
    <SectionCard
      applicationId={applicationId}
      name="quota"
      onDirty={onDirty}
      saved={Boolean(section)}
      values={() => filled(values)}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Inputs fields={QUOTA_FIELDS} values={values} set={set} />
      </div>
    </SectionCard>
  )
}

import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useSaveLicenceSection } from '@/features/licenceApps/api/licenceAppApi'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { useCitizenMe } from '@/features/citizen/api/citizenApi'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { useDrivingOptions } from '../api/drivingApi'
import {
  ADDRESS_FIELDS,
  asText,
  type FieldDef,
  filled,
  PERSONAL_FIELDS,
  type SectionName,
  type Values,
} from '../fields'

type Sections = Record<string, Record<string, unknown>>
type OnDirty = (name: SectionName, dirty: boolean) => void

/** The label of a field the server named, for example `personal.blood_group`. */
function useDrivingFieldLabel() {
  const { t } = useTranslation('driving')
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
  prefilled = false,
  onDirty,
  children,
}: {
  applicationId: string
  name: SectionName
  values: () => Record<string, unknown>
  saved: boolean
  /** Filled from the profile and not yet sent: shown as unsaved. */
  prefilled?: boolean
  onDirty: OnDirty
  children: ReactNode
}) {
  const { t } = useTranslation('driving')
  const apiError = useApiError()
  const save = useSaveLicenceSection(applicationId)
  const [wrong, setWrong] = useState<string[]>([])
  const label = useDrivingFieldLabel()
  const current = JSON.stringify(values())
  const [stored, setStored] = useState(prefilled ? '' : current)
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
  bloodGroups,
}: {
  fields: FieldDef[]
  values: Values
  set: (name: string, value: string) => void
  bloodGroups: string[]
}) {
  const { t } = useTranslation('driving')
  return (
    <>
      {fields.map((f) => {
        const label = t(`application.field.${f.name}`)
        if (f.name === 'blood_group') {
          return (
            <Field
              key={f.name}
              label={label}
              {...(f.optional ? { hint: t('application.optional') } : {})}
            >
              {(id, describedBy) => (
                <select
                  id={id}
                  aria-describedby={describedBy}
                  className={selectClass}
                  value={values[f.name] ?? ''}
                  onChange={(e) => set(f.name, e.target.value)}
                >
                  <option value="">{t('application.choose')}</option>
                  {bloodGroups.map((b) => (
                    <option key={b} value={b}>
                      {b}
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
            label={f.optional ? `${label} (${t('application.optional')})` : label}
            className={f.kind === 'long' ? 'sm:col-span-2' : ''}
          >
            {(id, describedBy) => (
              <Input
                id={id}
                aria-describedby={describedBy}
                className="min-h-11"
                type={f.kind}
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

function Personal({
  applicationId,
  section,
  initial = {},
  onDirty,
  bloodGroups,
}: {
  applicationId: string
  section?: object
  initial?: Values
  onDirty: OnDirty
  bloodGroups: string[]
}) {
  const [values, setValues] = useState(() =>
    section ? asText(section as Record<string, unknown>) : initial,
  )
  const set = (name: string, value: string) => setValues((v) => ({ ...v, [name]: value }))
  return (
    <SectionCard
      applicationId={applicationId}
      name="personal"
      onDirty={onDirty}
      saved={Boolean(section)}
      prefilled={!section && Object.keys(initial).length > 0}
      values={() => filled(values)}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Inputs fields={PERSONAL_FIELDS} values={values} set={set} bloodGroups={bloodGroups} />
      </div>
    </SectionCard>
  )
}

function Address({
  applicationId,
  section,
  initial = {},
  onDirty,
}: {
  applicationId: string
  section?: object
  initial?: Values
  onDirty: OnDirty
}) {
  const [values, setValues] = useState(() =>
    section ? asText(section as Record<string, unknown>) : initial,
  )
  const set = (name: string, value: string) => setValues((v) => ({ ...v, [name]: value }))
  return (
    <SectionCard
      applicationId={applicationId}
      name="address"
      onDirty={onDirty}
      saved={Boolean(section)}
      prefilled={!section && Object.keys(initial).length > 0}
      values={() => filled(values)}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Inputs fields={ADDRESS_FIELDS} values={values} set={set} bloodGroups={[]} />
      </div>
    </SectionCard>
  )
}

/** The driving licence application form (X6.1): who the applicant is and where they live. Each
 * part is saved on its own; the server checks all of them again at submit. */
export function DrivingForm({
  applicationId,
  sections,
  onDirty,
}: {
  applicationId: string
  sections: Sections
  onDirty: OnDirty
}) {
  const { t } = useTranslation('driving')
  const options = useDrivingOptions()
  const bloodGroups = options.data?.blood_groups ?? []
  const me = useCitizenMe()
  // the sections keep their own state: render them once the profile has answered (or failed)
  if (me.isLoading) return <LoadingState />
  const profile = me.data?.profile
  const known = (values: Values) =>
    Object.fromEntries(Object.entries(values).filter(([, v]) => Boolean(v)))
  const personal = known({
    name_bn: profile?.name_bn ?? '',
    name_en: profile?.name_en ?? '',
    father_name: profile?.father_name ?? '',
    mother_name: profile?.mother_name ?? '',
    mobile: profile?.mobile.replace(/^\+880/, '0') ?? '',
    email: profile?.email ?? '',
  })
  const address = known({ address: profile?.present_address ?? '' })
  return (
    <div className="grid gap-3">
      <p className="m-0 text-sm text-muted">{t('application.help')}</p>
      {options.data ? (
        <p className="m-0 text-sm text-muted">
          {t('application.minimumAge', { age: options.data.minimum_age })}
        </p>
      ) : null}
      <Personal
        onDirty={onDirty}
        applicationId={applicationId}
        bloodGroups={bloodGroups}
        initial={personal}
        {...(sections.personal ? { section: sections.personal } : {})}
      />
      <Address
        initial={address}
        onDirty={onDirty}
        applicationId={applicationId}
        {...(sections.address ? { section: sections.address } : {})}
      />
    </div>
  )
}

/** The submitted driving form, read only: the officer's review and the applicant after the
 * submit. */
export function DrivingSections({ sections }: { sections: Sections }) {
  const { t } = useTranslation('driving')
  const personal = asText(sections.personal)
  const address = asText(sections.address)
  const rows = (values: Values, fields: FieldDef[]) =>
    fields.map((f): [string, string] => [t(`application.field.${f.name}`), values[f.name] ?? ''])
  return (
    <div className="grid gap-4">
      {sections.personal ? (
        <div className="grid gap-2">
          <h3 className="m-0 text-sm font-semibold">{t('application.section.personal')}</h3>
          <dl className="m-0 grid gap-2 sm:grid-cols-2">
            {rows(personal, PERSONAL_FIELDS).map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs text-muted">{label}</dt>
                <dd className="m-0 break-words">{value || '—'}</dd>
              </div>
            ))}
          </dl>
        </div>
      ) : null}
      {sections.address ? (
        <div className="grid gap-2">
          <h3 className="m-0 text-sm font-semibold">{t('application.section.address')}</h3>
          <dl className="m-0 grid gap-2 sm:grid-cols-2">
            {rows(address, ADDRESS_FIELDS).map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs text-muted">{label}</dt>
                <dd className="m-0 break-words">{value || '—'}</dd>
              </div>
            ))}
          </dl>
        </div>
      ) : null}
    </div>
  )
}

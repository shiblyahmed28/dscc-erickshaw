import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { NidInput } from '@/shared/components/NidInput'
import { ageOn } from '../lib/age'
import { nidState } from '../lib/nid'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { AddressFields } from '@/features/geo/address/AddressFields'
import {
  addressProblems,
  EMPTY_ADDRESS,
  readAddress,
  sameAddress,
  writeAddress,
  type AddressValue,
} from '@/features/geo/address/address'
import type { PersonBody, PersonDetail } from '../types'

const GENDERS = ['MALE', 'FEMALE', 'THIRD_GENDER']
const MARITAL = ['SINGLE', 'MARRIED', 'WIDOWED', 'DIVORCED', 'SEPARATED']
// Schedule I item 9
const EDUCATION = [
  'NONE',
  'PSC',
  'JSC',
  'SSC',
  'HSC',
  'DIPLOMA',
  'HONOURS',
  'MASTERS',
  'PHD',
  'OTHER',
]

export interface FormResult {
  /** Create: every field. Edit: only what changed (a masked mobile is never sent back). */
  body: Partial<PersonBody>
  asOwner: boolean
  asDriver: boolean
  /** Only on edit, only when the user filled both. */
  nid?: string
  reason?: string
}

interface Props {
  /** Embedded use (counter wizard): no role toggles, own button label, nothing is created here. */
  embedded?: boolean
  submitLabel?: string
  /** Called whenever the typed values change (used for the "similar people" hint). */
  onDraftChange?: (body: PersonBody) => void
  mode: 'create' | 'edit'
  /** The present address must name an area inside DSCC (an owner's registration area, R-D9). */
  requireAddress?: boolean
  initial?: PersonDetail
  submitting: boolean
  error: string | null
  onSubmit: (r: FormResult) => void
  onCancel: () => void
}

const EMPTY: PersonBody = {
  name_bn: '',
  name_en: '',
  father_name: '',
  mother_name: '',
  spouse_name: '',
  date_of_birth: '',
  gender: '',
  mobile: '',
  email: '',
  occupation: '',
  education: 'NONE',
  education_other: '',
  marital_status: '',
  dependants_count: null,
  present_address: '',
  permanent_address: '',
  present_ward: null,
}

const addressesOf = (p: PersonDetail): { present: AddressValue; permanent: AddressValue } => ({
  present: readAddress(p as unknown as Record<string, unknown>, 'present'),
  permanent: readAddress(p as unknown as Record<string, unknown>, 'permanent'),
})

function fromDetail(p: PersonDetail): PersonBody {
  return {
    name_bn: p.name_bn,
    name_en: p.name_en,
    father_name: p.father_name,
    mother_name: p.mother_name,
    spouse_name: p.spouse_name,
    date_of_birth: p.date_of_birth,
    gender: p.gender,
    // an edit starts from what the viewer is allowed to see: a masked mobile is never sent back
    mobile: p.mobile.includes('•') ? '' : p.mobile,
    email: p.email,
    occupation: p.occupation,
    education: p.education,
    education_other: p.education_other ?? '',
    marital_status: p.marital_status,
    dependants_count: p.dependants_count,
    present_address: '',
    permanent_address: '',
    present_ward: null,
  }
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
      <legend className="px-1 text-sm font-semibold">{title}</legend>
      {children}
    </fieldset>
  )
}

/** Schedule I fields for a person (docs/GLOSSARY.md). Used by "Add person" and "Edit". */
export function PersonForm({
  mode,
  requireAddress = false,
  initial,
  submitting,
  error,
  onSubmit,
  onCancel,
  embedded,
  submitLabel,
  onDraftChange,
}: Props) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const [body, setBody] = useState<PersonBody>(initial ? fromDetail(initial) : EMPTY)
  const [asOwner, setAsOwner] = useState(false)
  const [asDriver, setAsDriver] = useState(false)
  const [same, setSame] = useState(false)
  const [newNid, setNewNid] = useState('')
  const [reason, setReason] = useState('')
  const [missing, setMissing] = useState<Set<string>>(new Set())
  const start = initial ? addressesOf(initial) : null
  const [present, setPresent] = useState<AddressValue>(start?.present ?? EMPTY_ADDRESS)
  const [permanent, setPermanent] = useState<AddressValue>(start?.permanent ?? EMPTY_ADDRESS)
  const [problems, setProblems] = useState<{ present: string[]; permanent: string[] }>({
    present: [],
    permanent: [],
  })

  const set = <K extends keyof PersonBody>(key: K, value: PersonBody[K]) =>
    setBody((b) => ({ ...b, [key]: value }))
  const age = ageOn(body.date_of_birth)
  useEffect(() => {
    onDraftChange?.(body)
  }, [body, onDraftChange])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const required: Array<keyof PersonBody> = ['name_bn', 'date_of_birth', 'gender']
    const lacking = new Set(required.filter((k) => !body[k]))
    setMissing(lacking)
    const permanentValue: AddressValue = same ? { ...present, is_outside_dscc: false } : permanent
    const found = {
      present: addressProblems(present, { inside: requireAddress }),
      permanent: addressProblems(permanentValue, { inside: false }),
    }
    setProblems(found)
    if (lacking.size > 0 || found.present.length > 0 || found.permanent.length > 0) return
    const full: PersonBody = {
      ...body,
      ...(writeAddress('present', present, false) as Partial<PersonBody>),
      ...(writeAddress('permanent', permanentValue, true) as Partial<PersonBody>),
    }
    let out: Partial<PersonBody> = full
    if (mode === 'edit' && initial) {
      const before = fromDetail(initial)
      const prior = addressesOf(initial)
      const personal = Object.fromEntries(
        (Object.keys(body) as Array<keyof PersonBody>)
          .filter((k) => body[k] !== before[k])
          .map((k) => [k, body[k]]),
      ) as Partial<PersonBody>
      out = {
        ...personal,
        ...(sameAddress(present, prior.present)
          ? {}
          : (writeAddress('present', present, false) as Partial<PersonBody>)),
        ...(sameAddress(permanentValue, prior.permanent)
          ? {}
          : (writeAddress('permanent', permanentValue, true) as Partial<PersonBody>)),
      }
    }
    const result: FormResult = { body: out, asOwner, asDriver }
    const corrected = nidState(newNid)
    if (mode === 'edit' && corrected.state === 'valid') {
      result.nid = corrected.digits
      result.reason = reason.trim()
    }
    onSubmit(result)
  }

  const req = (key: keyof PersonBody) => (missing.has(key) ? t('form.required') : undefined)
  const text = (key: keyof PersonBody, label: string, extra: Record<string, unknown> = {}) => (
    <TextField
      label={label}
      value={String(body[key] ?? '')}
      onChange={(e) => set(key, e.target.value as never)}
      error={req(key)}
      {...extra}
    />
  )

  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <Section title={t('form.identity')}>
        {text('name_bn', t('form.nameBn'))}
        {text('name_en', t('form.nameEn'))}
        {text('father_name', t('form.father'))}
        {text('mother_name', t('form.mother'))}
        {text('spouse_name', t('form.spouse'))}
        <div className="grid gap-1">
          <TextField
            label={t('form.dob')}
            type="date"
            value={body.date_of_birth}
            onChange={(e) => set('date_of_birth', e.target.value)}
            error={req('date_of_birth')}
          />
          {age !== null ? (
            <p className="m-0 text-[12.5px] text-muted">
              {t('form.age', { years: formatNumber(age, lang) })}
              {body.date_of_birth ? ` · ${formatDate(body.date_of_birth, lang)}` : ''}
            </p>
          ) : null}
        </div>
        <Field label={t('form.gender')} error={req('gender')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={body.gender}
              onChange={(e) => set('gender', e.target.value)}
            >
              <option value="">—</option>
              {GENDERS.map((g) => (
                <option key={g} value={g}>
                  {t(`gender.${g}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('form.marital')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={body.marital_status}
              onChange={(e) => set('marital_status', e.target.value)}
            >
              <option value="">—</option>
              {MARITAL.map((m) => (
                <option key={m} value={m}>
                  {t(`marital.${m}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('form.dependants')}
          type="number"
          min={0}
          max={60}
          value={body.dependants_count ?? ''}
          onChange={(e) =>
            set('dependants_count', e.target.value === '' ? null : Number(e.target.value))
          }
        />
        <Field label={t('form.education')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={body.education}
              onChange={(e) => set('education', e.target.value)}
            >
              {EDUCATION.map((o) => (
                <option key={o} value={o}>
                  {t(`education.${o}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        {body.education === 'OTHER' ? text('education_other', t('form.educationOther')) : null}
        {text('occupation', t('form.occupation'))}
      </Section>

      <Section title={t('form.contact')}>
        {text('mobile', t('form.mobile'), { inputMode: 'tel', dir: 'ltr' })}
        {text('email', t('form.email'), { type: 'email', dir: 'ltr' })}
      </Section>

      <Section title={t('form.address')}>
        <AddressFields
          legend={t('form.presentAddress')}
          value={present}
          onChange={setPresent}
          required={requireAddress}
          problems={problems.present}
        />
        <label className="flex min-h-11 items-center gap-2 sm:col-span-2">
          <input type="checkbox" checked={same} onChange={(e) => setSame(e.target.checked)} />
          {t('form.sameAddress')}
        </label>
        {same ? null : (
          <AddressFields
            legend={t('form.permanentAddress')}
            value={permanent}
            onChange={setPermanent}
            allowOutside
            problems={problems.permanent}
          />
        )}
      </Section>

      {mode === 'create' && !embedded ? (
        <Section title={t('form.roles')}>
          <label className="flex min-h-11 items-center gap-2">
            <input
              type="checkbox"
              checked={asOwner}
              onChange={(e) => setAsOwner(e.target.checked)}
            />
            {t('form.asOwner')}
          </label>
          <label className="flex min-h-11 items-center gap-2">
            <input
              type="checkbox"
              checked={asDriver}
              onChange={(e) => setAsDriver(e.target.checked)}
            />
            {t('form.asDriver')}
          </label>
        </Section>
      ) : mode === 'edit' ? (
        <Section title={initial?.has_nid === false ? t('form.addNid') : t('form.changeNid')}>
          <NidInput
            label={initial?.has_nid === false ? t('nid.label') : t('form.newNid')}
            value={newNid}
            onValueChange={setNewNid}
          />
          {initial?.has_nid === false ? (
            <p className="m-0 text-[12.5px] text-muted sm:col-span-2">{t('form.addNidNote')}</p>
          ) : (
            <TextField
              label={t('form.changeReason')}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              required={newNid !== ''}
            />
          )}
        </Section>
      ) : null}

      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      <div className="flex gap-2">
        <Button type="submit" disabled={submitting}>
          {submitting ? t('form.saving') : (submitLabel ?? t('form.save'))}
        </Button>
        <Button type="button" variant="outline" onClick={onCancel}>
          {t('form.cancel')}
        </Button>
      </div>
    </form>
  )
}
